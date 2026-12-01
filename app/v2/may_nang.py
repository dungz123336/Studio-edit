# -*- coding: utf-8 -*-
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""1.2.12 · ĐIỀU PHỐI VIỆC NẶNG giữa nhiều video chạy cùng lúc.

Mỗi video là một phiên AI riêng. Phần AI NGHĨ không tốn CPU máy, nhưng các phần MÁY NẶNG (đọc video: nhận giọng + proxy +
mắt máy · dựng nháp · dựng bản thật + chấm · làm lại bìa) mà chạy chồng nhau thì video nào cũng chậm (4K giành CPU).
→ Máy có N "chỗ nặng" (theo nhân + RAM). Phần nặng phải GIỮ một chỗ; hết chỗ thì chờ lượt. Nhờ vậy video B được đọc đúng
lúc AI của video A đang nghĩ, và hai lần dựng không giẫm lên nhau.

Khoá bằng khoá file của hệ điều hành (tiến trình chết là tự nhả — không bao giờ kẹt chỗ).
    with giu("dung", du_an, cho_toi_da=7200): ...
1.2.23 (T2-05): KHÔNG còn trần tổng thời gian chờ. Còn chờ chừng nào hàng còn nhúc nhích (người giữ chỗ có tiến độ trong
nhat-ky.txt / tệp trạng thái / tệp dự án, hoặc người giữ đổi, hoặc vé trước mình bớt đi). Người giữ đứng im quá TREO_GIAY
(cùng mốc 45 phút với watchdog của cau_noi) mà xác minh được đúng tiến trình đó (pid còn sống + thời điểm tạo khớp) → phía chờ
tắt cả cây tiến trình của nó như `nhanh huy-buoc` (ghi lỗi + nhật ký vào dự án đó) rồi giành chỗ. `cho_toi_da` = số giây tối đa
hàng KHÔNG nhúc nhích (không xác minh được người giữ đang treo) → MayBan (loai="cho": lỗi chờ, không phải lỗi việc).
Đặt STUDIO_CHO_NANG=<số> để ép số chỗ (0 = tắt điều phối); STUDIO_MAY_NANG_TREO=<giây> đổi mốc coi là treo (phép thử)."""
import os, sys, json, time, contextlib, subprocess

DATA = os.path.expanduser(os.environ.get("STUDIO_DATA") or "~/.studio-edit-video")
THU = os.path.join(DATA, "may-nang")
TREO_GIAY = 45 * 60      # người giữ chỗ không có tiến độ chừng này = treo (khớp TREO_GIAY của v3/cau_noi.py)
_AN = 0x08000000 if os.name == "nt" else 0


class MayBan(Exception):
    """hết `cho_toi_da` giây mà hàng máy nặng không nhúc nhích. loai="cho": việc KHÔNG hỏng — chạy lại lệnh là chờ tiếp
    (người gọi không được tính vào số lần lỗi tự làm tiếp)."""
    loai = "cho"


def _treo_giay():
    try:
        return max(1.0, float(os.environ.get("STUDIO_MAY_NANG_TREO") or TREO_GIAY))
    except ValueError:
        return float(TREO_GIAY)


def _ram_gb():
    try:
        if os.name == "nt":
            import ctypes

            class M(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                            ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong),
                            ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = M(); m.dwLength = ctypes.sizeof(M)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return m.ullTotalPhys / 1024 ** 3
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 1024 ** 3
    except Exception:
        return 8.0


def _so_cho_cau_hinh():
    """cau-hinh.json {"v3": {"so_cho": N}} (lõi 1.3) đè số chỗ nặng — đọc thẳng tệp vì v2 không import chung của v3"""
    try:
        p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cau-hinh.json")
        v = ((json.load(open(p, encoding="utf-8")) or {}).get("v3") or {}).get("so_cho")
        return int(v) if v not in (None, "", 0, "0") else None
    except Exception:
        return None


def so_cho():
    """số phần nặng chạy cùng lúc (1.2.21: KHÔNG trần cứng 1–2–3): max(1, min(luồng // 4, RAM GB // 8)) — mỗi phần nặng ~4 luồng + ~8 GB.
    STUDIO_CHO_NANG (0 = tắt điều phối) rồi cau-hinh.json v3.so_cho đè."""
    ep = os.environ.get("STUDIO_CHO_NANG")
    if ep is not None and ep.strip().isdigit():
        return int(ep)
    ch = _so_cho_cau_hinh()
    if ch is not None:
        return max(1, ch)
    luong, ram = os.cpu_count() or 2, _ram_gb()
    return max(1, min(int(luong) // 4, int(ram) // 8))


def _khoa(f):
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _nha(f):
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)
    except OSError:
        pass
    f.close()


# ───────── tiến trình: còn sống? đúng là tiến trình đã ghi cho<i>.json? (T2-05; PID có thể bị hệ tái dùng — xem T2-04)
def _pid_song(pid):
    """True còn chạy · False không còn · None không hỏi được"""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return None
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.OpenProcess.restype = wintypes.HANDLE
            k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
            h = k.OpenProcess(0x1000, False, pid)           # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return True if ctypes.get_last_error() == 5 else False      # 5: có nhưng không được hỏi · 87: không có PID này
            try:
                ma = wintypes.DWORD()
                if not k.GetExitCodeProcess(h, ctypes.byref(ma)):
                    return None
                return ma.value == 259                       # STILL_ACTIVE
            finally:
                k.CloseHandle(h)
        except Exception:
            return None
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return None


def _luc_tao(pid):
    """thời điểm (epoch) tiến trình được tạo; không hỏi được → None"""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return None
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.OpenProcess.restype = wintypes.HANDLE
            k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
            h = k.OpenProcess(0x1000, False, pid)
            if not h:
                return None
            try:
                class FT(ctypes.Structure):
                    _fields_ = [("lo", wintypes.DWORD), ("hi", wintypes.DWORD)]
                a, b, c, d = FT(), FT(), FT(), FT()
                if not k.GetProcessTimes(h, ctypes.byref(a), ctypes.byref(b), ctypes.byref(c), ctypes.byref(d)):
                    return None
                return ((a.hi << 32) | a.lo) / 1e7 - 11644473600.0
            finally:
                k.CloseHandle(h)
        except Exception:
            return None
    try:                                                     # Mac: ps -o etime= → [[dd-]hh:]mm:ss đã chạy
        r = subprocess.run(["ps", "-o", "etime=", "-p", str(pid)], capture_output=True, text=True, timeout=20)
        t = (r.stdout or "").strip()
        if not t:
            return None
        ngay, _, t = t.rpartition("-")
        so = [int(x) for x in t.split(":")]
        giay = int(ngay or 0) * 86400 + sum(v * 60 ** k for k, v in enumerate(reversed(so)))
        return time.time() - giay
    except Exception:
        return None


def _dung_nguoi(tt):
    """cho<i>.json `tt` còn đúng tiến trình đang chạy? True · False (đã chết / PID đã thuộc tiến trình khác) · None (không biết)"""
    pid, ts = (tt or {}).get("pid"), (tt or {}).get("ts")
    song = _pid_song(pid)
    if song is not True:
        return song
    if not ts:
        return None                                          # tệp kiểu cũ (≤ 1.2.22) không có mốc ghi → không xác minh được
    tao = _luc_tao(pid)
    if tao is None:
        return None
    return tao <= float(ts) + 2.0                            # tạo SAU lúc ghi tệp → PID đã bị tái dùng


def _doc_cho(i):
    try:
        with open(os.path.join(THU, f"cho{i}.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def _ghi_json(p, obj):
    tmp = f"{p}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    for k in range(20):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:                              # Windows: tệp đang được tiến trình khác đọc
            if k == 19:
                raise
            time.sleep(0.05 * (k + 1))


def _bo_cho_mo_coi(i):
    """cho<i>.json của tiến trình đã chết: chỉ xoá khi CHÍNH mình khoá được chỗ đó (không ai đang giữ → không xoá nhầm tệp vừa ghi)"""
    try:
        f = open(os.path.join(THU, f"cho{i}.lock"), "a+")
    except OSError:
        return False
    if not _khoa(f):
        f.close()
        return False
    try:
        tt = _doc_cho(i)
        if tt is not None and _dung_nguoi(tt) is False:
            os.remove(os.path.join(THU, f"cho{i}.json"))
            return True
    except OSError:
        pass
    finally:
        _nha(f)
    return False


def ai_dang_giu():
    """[{viec, du_an, luc, pid, ts}] các phần nặng đang chạy (để báo người dùng đang chờ ai).
    1.2.23 (T2-05): bỏ qua + xoá cho<i>.json mồ côi (tiến trình đã chết) — trước đây báo nhầm "đang làm phần nặng của X" cũ."""
    out = []
    for i in range(so_cho() or 0):
        tt = _doc_cho(i)
        if tt is None:
            continue
        if _dung_nguoi(tt) is False:
            _bo_cho_mo_coi(i)
            continue
        out.append(tt)
    return out


XEP = os.path.join(THU, "xep")
VE_SONG = 240          # vé không được chạm quá 4 phút (lệnh chờ đã thôi, không chạy lại) → bỏ qua


def _lay_ve(viec, du_an):
    """vé xếp hàng CÔNG BẰNG: ai chờ trước vào trước. Vé giữ nguyên khi lệnh hết giờ chờ rồi chạy lại (cùng việc + dự án)
    → video chờ lâu không bị video khác giành mất lượt mãi."""
    import hashlib
    os.makedirs(XEP, exist_ok=True)
    f = os.path.join(XEP, hashlib.md5(f"{viec}|{du_an}".encode("utf-8")).hexdigest()[:12] + ".json")
    try:
        if time.time() - os.path.getmtime(f) < VE_SONG:
            _cham_ve(f)
            return f
    except OSError:
        pass
    try:
        _ghi_json(f, {"viec": viec, "du_an": du_an, "tu": time.time()})
    except Exception:
        return None
    return f


def _cham_ve(f):
    if f:
        try:
            os.utime(f, None)
        except OSError:
            pass


def _bo_ve(f):
    if f:
        try:
            os.remove(f)
        except OSError:
            pass


def _so_truoc(ve):
    """số vé còn sống xếp TRƯỚC mình"""
    if not ve:
        return 0
    try:
        with open(ve, encoding="utf-8") as fh:
            cua = json.load(fh)["tu"]
    except Exception:
        return 0
    truoc = 0
    try:
        ds = os.listdir(XEP)
    except OSError:
        return 0
    for ten in ds:
        g = os.path.join(XEP, ten)
        if g == ve or not ten.endswith(".json"):
            continue
        try:
            if time.time() - os.path.getmtime(g) > VE_SONG:
                continue
            with open(g, encoding="utf-8") as fh:
                if json.load(fh)["tu"] < cua:
                    truoc += 1
        except Exception:
            continue
    return truoc


def _toi_luot(ve, n):
    """được thử giành chỗ khi số vé còn sống xếp TRƯỚC mình < số chỗ"""
    return _so_truoc(ve) < n


# ───────── tiến độ của người đang giữ chỗ
def _moc_nhanh(du_an, tt):
    """mốc tiến độ rẻ: nhat-ky.txt + .v3-*.json của dự án giữ chỗ + lúc nhận chỗ"""
    moc = float((tt or {}).get("ts") or 0)
    if du_an and os.path.isdir(du_an):
        ds = [os.path.join(du_an, "nhat-ky.txt")]
        try:
            ds += [os.path.join(du_an, x) for x in os.listdir(du_an) if x.startswith(".v3-") and x.endswith(".json")]
        except OSError:
            pass
        for p in ds:
            try:
                moc = max(moc, os.path.getmtime(p))
            except OSError:
                pass
    return moc


def _moc_sau(du_an, toi_da=20000):
    """mốc tiến độ đầy đủ: tệp mới nhất trong cả cây dự án (ffmpeg đang ghi khung / cache mà chưa ghi nhật ký vẫn là đang tiến)"""
    moc, dem = 0.0, 0
    for r, ds, fs in os.walk(du_an):
        for x in fs:
            dem += 1
            try:
                moc = max(moc, os.path.getmtime(os.path.join(r, x)))
            except OSError:
                pass
            if dem >= toi_da:
                return moc
    return moc


def _giet_cay(pid):
    """tắt tiến trình + mọi tiến trình con (ffmpeg, mô hình) → (được?, lời hệ)"""
    try:
        if os.name == "nt":
            r = subprocess.run(["taskkill", "/T", "/F", "/PID", str(int(pid))], capture_output=True, text=True, errors="replace",
                               timeout=60, creationflags=_AN)
            return r.returncode == 0, (r.stdout + r.stderr).strip()[-300:]
        import signal
        try:
            if os.getpgid(int(pid)) == int(pid):             # cau_noi chạy bước nền với start_new_session → cả nhóm là của nó
                os.killpg(int(pid), signal.SIGKILL)
            else:
                os.kill(int(pid), signal.SIGKILL)
        except ProcessLookupError:
            return True, "tiến trình đã thoát"
        return True, ""
    except Exception as ex:
        return False, f"{type(ex).__name__}: {ex}"


def _v3_khop(d, tt):
    """các .v3-<bước>.json đang 'chay' của dự án `d` thuộc ĐÚNG người giữ chỗ `tt` → (pid gốc để tắt, [(đường, trạng thái)]).
    cau_noi._chay_nen ghi pid = p.pid của Popen(chung.python_nen()); trên Windows đó là TRÌNH PHÓNG .venv/Scripts/pythonw.exe,
    còn cho<i>.json ghi os.getpid() của tiến trình python thật (con của trình phóng) → khớp theo pid HOẶC ppid (trình phóng),
    ppid chỉ được tính khi xác minh được (còn sống + tạo trước mốc ts, như _dung_nguoi). Khớp theo trình phóng → tắt từ trình phóng."""
    pid, ppid, ts = int(tt["pid"]), tt.get("ppid"), tt.get("ts")
    ung = {pid: "pid"}
    try:
        ppid = int(ppid) if ppid not in (None, "") else None
    except (TypeError, ValueError):
        ppid = None
    if ppid and ppid != pid and ts and _dung_nguoi({"pid": ppid, "ts": ts}) is True:
        ung[ppid] = "ppid"
    goc, ds = pid, []
    if not d or not os.path.isdir(d):
        return goc, ds
    try:
        ten = [x for x in os.listdir(d) if x.startswith(".v3-") and x.endswith(".json")]
    except OSError:
        return goc, ds
    for x in ten:
        p = os.path.join(d, x)
        try:
            with open(p, encoding="utf-8") as f:
                st = json.load(f)
        except (OSError, ValueError):
            continue
        if not isinstance(st, dict) or st.get("trang_thai") != "chay":
            continue
        try:
            sp = int(st.get("pid"))
        except (TypeError, ValueError):
            continue
        if sp not in ung:
            continue
        bd = st.get("bat_dau") or st.get("luc")
        tao = _luc_tao(sp)
        if bd and tao is not None and tao > float(bd) + 30.0:   # tiến trình tạo SAU lúc ghi tệp quá xa → tệp cũ, PID đã bị tái dùng
            continue
        ds.append((p, st))
        if ung[sp] == "ppid":
            goc = ppid
    return goc, ds


def _tat_nguoi_treo(i, tt, im, log):
    """người giữ chỗ i đứng im `im` giây trong khi có video chờ → tắt cả cây tiến trình như `nhanh huy-buoc`, ghi lỗi + nhật ký vào
    dự án đó (AI/Studio của video đó thấy rõ lý do và chạy lại). → True nếu đã tắt."""
    if _dung_nguoi(tt) is not True:                          # kiểm lại ngay trước khi tắt — không bao giờ tắt khi không chắc
        return False
    pid, d, viec = int(tt["pid"]), tt.get("du_an") or "", tt.get("viec") or "?"
    goc, ds = _v3_khop(d, tt)
    cau = (f"⛔ máy nặng: bước «{viec}» của việc này đứng im {int(im // 60)} phút (không có tiến độ) trong khi video khác chờ lượt "
           f"→ đã tắt tiến trình {goc} để nhường chỗ. Chạy lại đúng lệnh vừa rồi (phần đã xong vẫn giữ trong cache).")
    # ghi 'loi' TRƯỚC khi tắt: cau_noi của video đó thấy tiến trình chết sẽ đọc lại trạng thái — phải thấy đúng lý do này,
    # không phải chẩn "dừng giữa chừng — không rõ nguyên nhân" (E-13). Tắt hỏng → trả lại trạng thái cũ.
    da_ghi = []
    for p, st in ds:
        try:
            _ghi_json(p, dict(st, trang_thai="loi", loai="treo_may_nang", loi=cau, luc=time.time()))
            da_ghi.append((p, st))
        except OSError as ex:
            log(f"⚠ không cập nhật được {p}: {ex}")
    ok, loi = _giet_cay(goc)
    can = {goc, pid}
    for _ in range(20):                                      # chờ hệ thu hồi tiến trình (khoá tệp nhả theo)
        if all(_pid_song(x) is False for x in can):
            break
        time.sleep(0.25)
    if goc != pid and _pid_song(pid) is not False:           # trình phóng đã tắt mà con còn (hiếm) → tắt thẳng cây con
        _giet_cay(pid)
        for _ in range(20):
            if _pid_song(pid) is False:
                break
            time.sleep(0.25)
    if _pid_song(pid) is not False:
        for p, st in da_ghi:                                 # chưa tắt được → trả trạng thái 'chay' như cũ (không báo lỗi oan)
            try:
                _ghi_json(p, st)
            except OSError as ex:
                log(f"⚠ không trả lại được trạng thái {p}: {ex}")
        log(f"⚠ không tắt được phần nặng treo của {os.path.basename(str(d)) or '?'} ({viec}, pid {goc}): {loi or 'vẫn còn chạy'} — tiếp tục chờ")
        return False
    if d and os.path.isdir(d):
        try:
            with open(os.path.join(d, "nhat-ky.txt"), "a", encoding="utf-8") as f:
                f.write(time.strftime("%H:%M:%S ") + cau + "\n")
        except OSError as ex:
            log(f"⚠ không ghi được nhật ký của {d}: {ex}")
    if not ds:
        log(f"⚠ {os.path.basename(str(d)) or 'video khác'}: không thấy tệp trạng thái bước nền nào khớp tiến trình {pid} — "
            "chỉ ghi được nhật ký dự án")
    try:                                                     # tệp người giữ của tiến trình đã tắt
        os.remove(os.path.join(THU, f"cho{i}.json"))
    except OSError:
        pass
    log(f"⚠ phần nặng của {os.path.basename(str(d)) or 'video khác'} ({viec}) đứng im {int(im // 60)} phút → đã tắt tiến trình {goc}, "
        "giành chỗ cho video đang chờ")
    return True


def _cung_du_an(a, b):
    if not a or not b:
        return False
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


@contextlib.contextmanager
def giu(viec, du_an="", cho_toi_da=None, log=print):
    """giữ một chỗ nặng. Chờ KHÔNG giới hạn tổng chừng nào hàng còn nhúc nhích; người giữ treo (đứng im > TREO_GIAY, xác minh
    được) → tắt nó, giành chỗ; hàng đứng im quá `cho_toi_da` giây (mặc định STUDIO_CHO_TOI_DA hoặc 540) mà không tắt được ai → MayBan."""
    n = so_cho()
    if n <= 0:
        yield None
        return
    os.makedirs(THU, exist_ok=True)
    if cho_toi_da is None:
        try:
            cho_toi_da = float(os.environ.get("STUDIO_CHO_TOI_DA") or 540)
        except ValueError:
            cho_toi_da = 540.0
    treo = _treo_giay()

    def _bao(s):
        log(s, flush=True) if log is print else log(s)

    t0, da_bao, giu_f, so, t_bao = time.time(), False, None, None, 0.0
    t_tien = t0                                   # lần cuối thấy hàng nhúc nhích
    moc_cu, nguoi_cu, truoc_cu, t_sau, moc_sau, da_canh = {}, None, None, {}, {}, set()
    ve = _lay_ve(viec, du_an)
    while giu_f is None:
        truoc = _so_truoc(ve)
        if truoc < n:
            for i in range(n):
                p_khoa = os.path.join(THU, f"cho{i}.lock")
                try:
                    f = open(p_khoa, "a+")
                except OSError as ex:
                    _bo_ve(ve)
                    raise RuntimeError(f"không mở được tệp khoá máy nặng {p_khoa}: {ex}") from ex
                if _khoa(f):
                    giu_f, so = f, i
                    break
                f.close()
        if giu_f is not None:
            break
        bay = time.time()
        # — hàng có nhúc nhích không: vé trước mình bớt / người giữ đổi / người giữ có tiến độ
        nguoi = {}
        for i in range(n):
            tt = _doc_cho(i)
            if tt and _dung_nguoi(tt) is not False:
                nguoi[i] = tt
        khoa_nguoi = tuple(sorted((i, str(t.get("pid")), str(t.get("ts"))) for i, t in nguoi.items()))
        if truoc_cu is not None and truoc < truoc_cu:
            t_tien = bay
        if nguoi_cu is not None and khoa_nguoi != nguoi_cu:
            t_tien = bay
            moc_cu, t_sau, moc_sau, da_canh = {}, {}, {}, set()
        truoc_cu, nguoi_cu = truoc, khoa_nguoi
        treo_nhat = None
        for i, tt in nguoi.items():
            d = tt.get("du_an") or ""
            moc = _moc_nhanh(d, tt)
            if bay - moc > treo and d and os.path.isdir(d) and bay - t_sau.get(i, 0.0) >= 60:
                t_sau[i] = bay                    # nhật ký im lâu → soát cả cây dự án (tối đa mỗi phút một lần)
                moc_sau[i] = _moc_sau(d)
            moc = max(moc, moc_sau.get(i, 0.0))
            if i in moc_cu and moc > moc_cu[i]:
                t_tien = max(t_tien, min(moc, bay))
            moc_cu[i] = max(moc, moc_cu.get(i, 0.0))
            im = bay - moc
            if im > treo and not _cung_du_an(d, du_an) and (treo_nhat is None or im > treo_nhat[2]):
                treo_nhat = (i, tt, im)
        if treo_nhat and truoc < n:               # chỉ video đã tới lượt mới tắt người treo (không cả hàng cùng tắt)
            i, tt, im = treo_nhat
            if _tat_nguoi_treo(i, tt, im, log):
                t_tien = time.time()
                continue
            if i not in da_canh:
                da_canh.add(i)
                _bao(f"⚠ phần nặng của {os.path.basename(str(tt.get('du_an', ''))) or 'video khác'} ({tt.get('viec')}) đứng im "
                     f"{int(im // 60)} phút nhưng không xác minh được đúng tiến trình (pid {tt.get('pid')}) nên không tắt — chờ tiếp, "
                     f"tối đa {int(cho_toi_da // 60)} phút hàng không nhúc nhích")
        if not da_bao:
            dang = ", ".join(f"{os.path.basename(str(x.get('du_an', '')))} ({x.get('viec')})" for x in nguoi.values()) or "video khác"
            _bao(f"⏳ Máy đang làm phần nặng của {dang} — chờ lượt (các phần AI nghĩ vẫn chạy song song)…")
            da_bao, t_bao = True, time.time()
        elif time.time() - t_bao > 300:                  # 1.2.19: nhịp tim mỗi 5 phút → watchdog (cầu nối/Studio) không coi chờ lượt là treo
            _bao(f"⏳ vẫn chờ lượt máy nặng ({int((time.time() - t0) // 60)} phút; hàng nhúc nhích lần cuối "
                 f"{int((time.time() - t_tien) // 60)} phút trước)…")
            t_bao = time.time()
        _cham_ve(ve)
        if time.time() - t_tien > cho_toi_da:
            raise MayBan(f"máy đang bận dựng video khác: hàng máy nặng không nhúc nhích {int((time.time() - t_tien) // 60)} phút "
                         "và không xác minh được để tắt phần đang giữ chỗ — việc này KHÔNG hỏng, chạy lại đúng lệnh vừa rồi để chờ tiếp "
                         "(vé xếp hàng giữ thêm 4 phút)")
        time.sleep(3)
    _bo_ve(ve)
    if da_bao:
        log(f"▶ Tới lượt sau {time.time() - t0:.0f}s chờ.", flush=True) if log is print else log("tới lượt")
    try:
        _ghi_json(os.path.join(THU, f"cho{so}.json"), {"viec": viec, "du_an": du_an, "luc": time.strftime("%H:%M:%S"),
                                                       "pid": os.getpid(), "ppid": os.getppid(), "ts": time.time()})
    except Exception as ex:                               # thiếu tệp này: video chờ không biết ai giữ chỗ / không tắt được nếu treo
        _bao(f"⚠ không ghi được tệp giữ chỗ máy nặng cho{so}.json ({type(ex).__name__}: {ex}) — vẫn làm tiếp")
    try:
        yield so
    finally:
        try:
            tt = _doc_cho(so)
            if tt is None or str(tt.get("pid")) == str(os.getpid()):
                os.remove(os.path.join(THU, f"cho{so}.json"))
        except OSError:
            pass
        _nha(giu_f)
