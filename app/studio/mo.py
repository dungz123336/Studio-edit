#!/usr/bin/env python3
# © 2026 GENoS Studio. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""Mở Studio.

    python studio/mo.py            # bật server (nếu chưa) + mở cửa sổ app riêng
    python studio/mo.py --chi-bat  # chỉ bật server
    python studio/mo.py --tat      # tắt server của mình (mọi cổng có thể); mã thoát 1 = vẫn còn chạy sau 20 s
    python studio/mo.py --loi-tat  # tạo lối tắt "GENoS Studio" ngoài Desktop
"""
import hashlib, json, os, socket, subprocess, sys, time, unicodedata, urllib.request
from moi_truong import python_da_chon

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.expanduser(os.environ.get("STUDIO_DATA") or "~/.studio-edit-video")
WIN = os.name == "nt"
SERVER_PY = os.path.join(HERE, "server.py")
APP_ID = "studio-edit-video"

# ---- cổng (1.2.23 A-18 / T1-15): cổng mặc định 4777; bị chương trình khác (hoặc Studio của TÀI KHOẢN KHÁC trên cùng máy) giữ
# → tự chọn cổng trống kế tiếp, ghi vào DATA/cong.json (lần sau dùng lại — giữ nguyên gốc trang để giao diện nhớ cài đặt).
# STUDIO_PORT đặt tay = ép cổng: không tự đổi, bận thì báo rõ (cổng do mo.py tự chọn truyền xuống tiến trình con KHÔNG tính là ép).
CONG_GOC = 4777
DAI_CONG = range(4790, 4890)                 # cổng dự phòng (bỏ cổng kho cong_kho và 4801 của kho thử)
P_CONG = os.path.join(DATA, "cong.json")
CHO_TOI_DA = 90                              # giây chờ server nghe cổng, CHỪNG NÀO tiến trình server còn sống (máy HDD + quét virus)


def _cong_hop_le(c):
    try:
        c = int(c)
    except (TypeError, ValueError):
        return None
    return c if 1024 <= c <= 65535 else None


# STUDIO_PORT có hai nguồn: NGƯỜI DÙNG đặt (ép cổng) hoặc chính mo.py truyền cho server khi tự chọn cổng dự phòng — tiến trình
# con của server (mo.py --chi-bat do khoi_dong_lai gọi sau cập nhật) thừa hưởng biến này. mo.py đánh dấu cổng tự chọn bằng
# STUDIO_CONG_TU_CHON = cùng số → mo.py con hiểu đó là cổng nhớ, KHÔNG phải cổng người dùng ép (không báo "bỏ biến STUDIO_PORT"
# với khách chưa từng đặt biến này, và được tự đổi cổng nếu cổng đó bị chiếm).
BIEN_TU_CHON = "STUDIO_CONG_TU_CHON"


def _cong_moi_truong(env=None):
    """→ (cổng người dùng ép | None, cổng mo.py tự chọn được thừa hưởng | None)"""
    env = os.environ if env is None else env
    c = _cong_hop_le((env.get("STUDIO_PORT") or "").strip())
    if c and (env.get(BIEN_TU_CHON) or "").strip() == str(c):
        return None, c
    return c, None


CONG_EP, CONG_THUA_HUONG = _cong_moi_truong()


def _cong_ghi():
    try:
        with open(P_CONG, encoding="utf-8") as f:
            return _cong_hop_le((json.load(f) or {}).get("cong"))
    except (OSError, ValueError, AttributeError):
        return None


CONG = CONG_EP or CONG_THUA_HUONG or _cong_ghi() or CONG_GOC
URL = f"http://127.0.0.1:{CONG}"


def _cac_cong_cua_minh():
    """các cổng Studio của mình CÓ THỂ đang chạy: cổng hiện tại (ép / thừa hưởng / nhớ), cổng nhớ trong cong.json, cổng gốc"""
    return list(dict.fromkeys(c for c in (CONG, _cong_ghi(), CONG_GOC) if c))


def _env_server(cong):
    """biến môi trường cho tiến trình server: STUDIO_PORT = cổng; cổng tự chọn thì kèm dấu STUDIO_CONG_TU_CHON (xem trên)"""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", STUDIO_PORT=str(cong))
    if CONG_EP:
        env.pop(BIEN_TU_CHON, None)
    else:
        env[BIEN_TU_CHON] = str(cong)
    return env


def _dat_cong(c):
    global CONG, URL
    CONG, URL = c, f"http://127.0.0.1:{c}"


def _ghi_cong(c):
    """nhớ cổng đã dùng (ghi nguyên tử). Cổng ép bằng STUDIO_PORT thì không ghi."""
    if CONG_EP:
        return
    try:
        os.makedirs(DATA, exist_ok=True)
        tam = f"{P_CONG}.{os.getpid()}.tmp"
        with open(tam, "w", encoding="utf-8") as f:
            json.dump({"cong": c, "luc": time.time()}, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tam, P_CONG)
    except OSError as e:
        _nhat_ky(f"không ghi được {P_CONG}: {e}")


def ma_data(data=None):
    """định danh thư mục dữ liệu (≈ tài khoản hệ điều hành) — server trả trong /api/ping để mo.py chỉ nhận Studio CỦA MÌNH.
    PHẢI giống hệt du_lieu.ma_data()."""
    d = os.path.normcase(os.path.realpath(os.path.expanduser(data or DATA)))
    return hashlib.sha256(unicodedata.normalize("NFC", d).encode("utf-8")).hexdigest()[:16]


_MO_KHONG_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # 127.0.0.1 không bao giờ đi qua proxy hệ thống


def _ping(cong, cho=0.8):
    try:
        with _MO_KHONG_PROXY.open(f"http://127.0.0.1:{cong}/api/ping", timeout=cho) as r:
            j = json.load(r)
        return j if isinstance(j, dict) and j.get("app") == APP_ID else None
    except Exception:
        return None


def cua_ai(cong):
    """→ 'minh' (Studio của thư mục dữ liệu này) | 'khac' (Studio của tài khoản/thư mục dữ liệu khác) | None (không phải Studio)
    Server chưa trả `ma_data` (bản cũ) → coi là 'minh' như trước."""
    j = _ping(cong)
    if not j:
        return None
    m = j.get("ma_data")
    return "minh" if (m is None or m == ma_data()) else "khac"


def dang_chay():
    return cua_ai(CONG) == "minh"


# ---- 1.2.23 (T2-16): lưới an toàn khi tệp Studio bị chép đè lúc server CŨ còn chạy (bộ cài không tắt được, người dùng chép tay, bộ cài
# Mac chưa tắt Studio): server cũ chạy mã cũ trong RAM trên tệp mới → lỗi lạ / "đã cập nhật mà lỗi vẫn còn". /api/ping trả `ban`
# (VERSION lúc server khởi động); khác VERSION trên đĩa → tắt server cũ rồi bật bản mới. Server bản cũ chưa trả `ban` → bỏ qua như trước.
P_VERSION = os.path.join(os.path.dirname(HERE), "VERSION")


def ban_tren_dia():
    try:
        with open(P_VERSION, encoding="utf-8-sig") as f:
            return f.read().strip() or None
    except OSError:
        return None


def lech_ban(cong):
    """→ (bản đang chạy, bản trên đĩa) khi Studio CỦA MÌNH ở cổng này chạy bản khác tệp trên đĩa; không thì None"""
    j = _ping(cong, cho=2.0)
    if not j or (j.get("ma_data") not in (None, ma_data())):
        return None
    chay, dia = str(j.get("ban") or "").strip(), ban_tren_dia()
    if not chay or chay == "?" or not dia or chay == dia:
        return None
    return chay, dia


def _thay_ban_cu(cong, lech):
    """tắt Studio bản cũ (mọi cổng của mình) để bật bản trên đĩa. → True khi đã tắt hết; False (đã báo người dùng) khi không tắt được
    — khi đó KHÔNG bật server thứ hai trên cùng dữ liệu, cửa sổ mở vào Studio đang chạy."""
    chay, dia = lech
    _nhat_ky(f"Studio ở cổng {cong} đang chạy bản {chay} nhưng tệp trên đĩa là bản {dia} (vừa cài/chép đè) → tắt bản cũ, bật bản mới")
    con = tat()
    if not con:
        return True
    hop_thoai(f"Studio bản cũ ({chay}) vẫn đang chạy nên bản mới ({dia}) vừa cài chưa được dùng — Studio cũ không tắt được sau 20 giây "
              "(có thể đang bận một việc nặng).\n\nĐóng Studio (hoặc khởi động lại máy) rồi mở lại lối tắt. Cửa sổ sẽ mở vào Studio "
              f"đang chạy để bạn dùng tiếp.\n\nNhật ký: {os.path.join(DATA, 'mo-studio.log')}")
    return False


# ---- 1.2.23 (A-18 vòng 3): Studio CỦA MÌNH đang bận (máy 8 GB đang dựng / swap, quét virus) trả ping chậm hơn 0,8 s — KHÔNG được coi
# là "chương trình khác giữ cổng" rồi bật server THỨ HAI trên cùng thư mục dữ liệu (hai hàng việc, dọn rác nhầm) và đổi cong.json
# làm Studio cũ mồ côi. mo.py ghi pid server nó bật vào DATA/server-<cổng>.pid; cổng của mình đang bị giữ mà ping không trả lời thì:
#   pid trong tệp còn sống → đó là Studio của mình đang bận → chờ nó (ping lại với hạn dài), không bật thêm;
#   không có tệp pid (Studio do bản cũ bật) → ping lại vài lần với hạn dài trước khi kết luận.
CHO_BAN = (2.0, 4.0, 8.0)                    # các lần ping lại cổng của mình đang bị giữ (giây)


def _p_pid(cong):
    return os.path.join(DATA, f"server-{cong}.pid")


def _ghi_pid(cong, pid):
    try:
        os.makedirs(DATA, exist_ok=True)
        tam = f"{_p_pid(cong)}.{os.getpid()}.tmp"
        with open(tam, "w", encoding="utf-8") as f:
            f.write(f"{pid}\n{cong}\n{time.time():.0f}\n")
        os.replace(tam, _p_pid(cong))
    except OSError as e:
        _nhat_ky(f"không ghi được {_p_pid(cong)}: {e}")


def _pid_server(cong):
    """pid server do mo.py bật ở cổng này (tệp server-<cổng>.pid) nếu tiến trình còn sống, không thì None"""
    try:
        with open(_p_pid(cong), encoding="utf-8") as f:
            d = f.read().split()
        pid, c, luc = int(d[0]), int(d[1]), float(d[2]) if len(d) > 2 else 0.0
    except (OSError, ValueError, IndexError):
        return None
    kd = _luc_khoi_dong_may()
    if kd and luc < kd - 60:                                       # tệp từ trước lần khởi động máy này → pid đã bị dùng lại
        return None
    return pid if c == cong and _pid_song(pid) else None


def _luc_khoi_dong_may():
    """mốc giờ máy khởi động (giây epoch) hoặc None"""
    try:
        if WIN:
            import ctypes
            k = ctypes.windll.kernel32
            k.GetTickCount64.restype = ctypes.c_ulonglong
            return time.time() - k.GetTickCount64() / 1000.0
        if sys.platform == "darwin":
            r = subprocess.run(["sysctl", "-n", "kern.boottime"], capture_output=True, timeout=5)
            import re
            m = re.search(rb"sec\s*=\s*(\d+)", r.stdout)
            return float(m.group(1)) if m else None
    except Exception:
        return None
    return None


def _xoa_pid(cong):
    try:
        os.remove(_p_pid(cong))
    except OSError:
        pass


def _minh_dang_ban(cong):
    """cổng đang bị giữ (không bind được) và server mo.py bật ở cổng đó còn sống → Studio của mình (đang bận)"""
    return _pid_server(cong) is not None and not cong_trong(cong)


def _cho_cua_minh(cong):
    """cổng của mình bị giữ mà ping 0,8 s không trả lời → ping lại với hạn dài. → 'minh' | 'khac' | 'ban' (Studio của mình còn sống
    nhưng chưa trả lời — KHÔNG bật thêm) | None (không phải Studio / không xác định được là của mình).
    Chỉ chờ khi có bằng chứng là của mình (pid server mo.py bật ở cổng này còn sống) — cổng gốc bị app khác giữ thì không bắt khách
    chờ thêm mỗi lần mở."""
    if _pid_server(cong) is None:
        return None
    for cho in CHO_BAN:
        j = _ping(cong, cho=cho)
        if j:
            m = j.get("ma_data")
            return "minh" if (m is None or m == ma_data()) else "khac"
        if cong_trong(cong):                                    # vừa tắt hẳn → cổng trống
            return None
    return "ban" if _minh_dang_ban(cong) else None


def cong_trong(c):
    """thử bind 127.0.0.1:c. Windows: SO_EXCLUSIVEADDRUSE (không bị lừa bởi socket SO_REUSEADDR của app khác);
    macOS: SO_REUSEADDR (cổng TIME_WAIT sau khi Studio vừa tắt vẫn tính là trống — server cũng bind kiểu này)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if WIN and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        elif not WIN:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", c))
        return True
    except OSError:
        return False
    finally:
        s.close()


def _cong_kho():
    try:
        with open(os.path.join(DATA, "cai-dat.json"), encoding="utf-8") as f:
            return _cong_hop_le((json.load(f) or {}).get("cong_kho")) or 4789
    except (OSError, ValueError, AttributeError):
        return 4789


class LoiMo(Exception):
    """lỗi mở Studio — câu tiếng Việt cho người dùng"""


def chon_cong():
    """→ (cổng, đang_chạy_sẵn). Studio của mình đang chạy ở cổng nhớ / cổng gốc → dùng luôn. Không thì cổng nhớ nếu trống,
    rồi cổng gốc, rồi dải dự phòng. Ném LoiMo khi không có cổng dùng được."""
    dau = [CONG] if CONG_EP else _cac_cong_cua_minh()
    da_xet = {}
    for c in dau:
        ai = cua_ai(c)
        if ai is None and not cong_trong(c):                   # A-18 vòng 3: cổng của mình bị giữ, ping chậm → hỏi lại kỹ
            ai = _cho_cua_minh(c)
            if ai == "ban":
                _nhat_ky(f"Studio của mình ở cổng {c} đang bận (chưa trả lời ping) — dùng nó, không bật server thứ hai")
                return c, True
        if ai == "minh":
            return c, True
        da_xet[c] = ai
    if CONG_EP:
        ung = [CONG]
    else:
        tranh = {_cong_kho(), 4801}
        ung = list(dict.fromkeys(dau + [c for c in DAI_CONG if c not in tranh]))
    ban = []
    for c in ung:
        ai = da_xet[c] if c in da_xet else cua_ai(c)
        if ai == "minh":
            return c, True
        if ai is None and cong_trong(c):
            return c, False
        ban.append(f"{c}" + (" (Studio của tài khoản khác trên máy này)" if ai == "khac" else ""))
    if CONG_EP:
        raise LoiMo(f"Cổng {CONG} (đặt bằng biến môi trường STUDIO_PORT) đang bị chương trình khác dùng"
                    + (" — đó là Studio của tài khoản khác trên máy này" if ban and "tài khoản khác" in ban[0] else "")
                    + ". Bỏ biến STUDIO_PORT để Studio tự chọn cổng trống, hoặc đặt cổng khác.")
    raise LoiMo(f"Không còn cổng trống cho Studio (đã thử {ung[0]}–{ung[-1]}). Tắt bớt chương trình đang chạy rồi mở lại.")


# ---- báo lỗi khi mở (1.2.23 T1-15 / A-19): mo.py chạy dưới pythonw / wscript / Finder — KHÔNG có cửa sổ dòng lệnh, nên
# mọi lần mở hỏng đều hiện HỘP THOẠI tiếng Việt + ghi DATA/mo-studio.log, không bao giờ thoát im lặng.
def _nhat_ky(chu):
    try:
        os.makedirs(DATA, exist_ok=True)
        with open(os.path.join(DATA, "mo-studio.log"), "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} · {chu}\n")
    except OSError:
        pass


def hop_thoai(chu, tieu="GENoS Studio", thong_tin=False):
    """hộp thoại lỗi của hệ điều hành (chờ người dùng bấm OK). Không hiện được thì thôi (đã ghi nhật ký + stderr).
    thong_tin=True → biểu tượng thông tin thay vì lỗi (C-18: báo đã tự khôi phục lần cập nhật dở)."""
    if os.environ.get("STUDIO_KHONG_HOP_THOAI"):
        return
    try:
        if WIN:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, chu, tieu, (0x40 if thong_tin else 0x10) | 0x10000 | 0x40000)   # ICON | SETFOREGROUND | TOPMOST
        elif sys.platform == "darwin":
            subprocess.run(["osascript", "-e", "on run argv", "-e",
                            f'display dialog (item 1 of argv) buttons {{"OK"}} default button 1 with title "{tieu}" '
                            f'with icon {"note" if thong_tin else "stop"}',
                            "-e", "end run", chu], capture_output=True, timeout=3600)
        # Linux: bỏ — Linux chưa hỗ trợ (chỉ stderr + nhật ký)
    except Exception as e:
        _nhat_ky(f"không hiện được hộp thoại: {type(e).__name__}: {e}")


# 1.2.23 (A-24): lời chỉ cách sửa trỏ tới BỘ CÀI THẬT (khách dùng app, không có kênh "mở Claude và nhắn…" khi Studio không mở được)
LOI_CAI_LAI = ("Mở thư mục bộ cài Studio đã tải về (link trong thư giao hàng) và chạy lại "
               + ("«CAI DAT - Windows.cmd»" if WIN else "«CAI DAT - Mac.command»")
               + " — bộ cài tự làm tiếp phần còn thiếu, không mất dữ liệu.")


def bao_loi(chu, ma=1):
    """báo lỗi mở Studio cho NGƯỜI DÙNG (stderr + nhật ký + hộp thoại) rồi thoát mã `ma`"""
    _nhat_ky(chu.replace("\n", " ⏎ "))
    try:
        print(chu, file=sys.stderr, flush=True)
    except Exception:
        pass
    hop_thoai(chu)
    raise SystemExit(ma)


def _pid_song(pid):
    """tiến trình còn sống? (tiến trình của tài khoản khác: coi như sống)"""
    if not pid or pid <= 0:
        return False
    if WIN:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, int(pid))                 # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return k.GetLastError() == 5                           # ERROR_ACCESS_DENIED → có, của người khác
        try:
            ma = ctypes.c_ulong()
            return bool(k.GetExitCodeProcess(h, ctypes.byref(ma))) and ma.value == 259   # STILL_ACTIVE
        finally:
            k.CloseHandle(h)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


P_KHOA_MO = os.path.join(DATA, ".mo-khoa")
KHOA_RONG_GIAY = 10                          # khoá chưa có pid quá ngần này giây mới coi là bỏ quên (T1-15 vòng 2)


def _doc_pid_khoa():
    """pid ghi trong .mo-khoa → số nguyên dương, hoặc -1 khi tệp rỗng / toàn NUL / chữ lạ / số âm / đọc lỗi"""
    try:
        with open(P_KHOA_MO, "rb") as f:
            s = f.read(64).decode("ascii", "replace").strip().strip("\x00").strip()
        pid = int(s) if s.isdigit() else -1
        return pid if pid > 0 else -1
    except (OSError, ValueError):
        return -1


def _lay_khoa_mo(han=CHO_TOI_DA + 30):
    """khoá 'đang mở Studio' — khách bấm lối tắt nhiều lần thì chỉ MỘT lần bật server, các lần sau chờ nó.
    → True (giữ khoá) | False (lần mở khác đã làm Studio chạy, hoặc chờ quá hạn)."""
    os.makedirs(DATA, exist_ok=True)
    het = time.time() + han
    while True:
        try:
            fd = os.open(P_KHOA_MO, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                os.write(fd, str(os.getpid()).encode())
            finally:
                os.close(fd)
            return True
        except FileExistsError:
            pass
        except OSError as e:                                       # thư mục dữ liệu không ghi được → không khoá, vẫn mở
            _nhat_ky(f"không tạo được khoá mở {P_KHOA_MO}: {e}")
            return True
        # T1-15 đợt 2: tuổi khoá tính TÁCH khỏi việc đọc/parse nội dung. Bản trước để getmtime sau int() trong cùng try → nội
        # dung rác (toàn byte NUL — NTFS để lại khi mất điện lúc đang khởi động, hay chữ lạ) làm ValueError → tuoi giả 0 →
        # khoá không bao giờ được gỡ, mọi lần bấm lối tắt chờ 2 phút rồi báo "đang được lần mở khác khởi động" mãi mãi.
        try:
            tuoi = time.time() - os.path.getmtime(P_KHOA_MO)
        except OSError:
            tuoi = 0.0                                             # chỉ khi tệp vừa bị xoá (lần mở kia trả khoá) — vòng sau lấy lại
        pid = _doc_pid_khoa()                                      # > 0 | -1 = rỗng / rác / NUL / đọc lỗi (coi như "đang ghi")
        if pid <= 0 and tuoi < 0:
            tuoi = -tuoi                                           # đồng hồ máy bị lùi: mtime "ở tương lai" của khoá rác cũng già dần
        # khoá bỏ quên: pid đã chết, khoá quá hạn, hoặc tệp rỗng/rác mà đã cũ > KHOA_RONG_GIAY (lần mở kia chết giữa O_EXCL và
        # write, hoặc mất điện để lại byte rác). Tệp rỗng/rác còn mới thì coi là lần mở kia đang ghi pid — không xoá (bản trước
        # đọc tệp rỗng thành pid 0 → xoá khoá của lần mở đang chạy → hai lần bấm sát nhau bật HAI server).
        if (pid > 0 and not _pid_song(pid)) or tuoi > han or (pid <= 0 and tuoi > KHOA_RONG_GIAY):
            try:
                os.remove(P_KHOA_MO)                               # khoá bỏ quên (lần mở trước chết giữa chừng)
            except OSError:
                pass
            continue
        if dang_chay():
            return False
        if time.time() > het:
            return False
        time.sleep(0.3)


def _tra_khoa_mo():
    try:
        with open(P_KHOA_MO, encoding="utf-8") as f:
            if f.read().strip() != str(os.getpid()):
                return
        os.remove(P_KHOA_MO)
    except OSError:
        pass


def _ly_do_chet(p_log, vi_tri, ma, cong):
    """server thoát sớm → câu giải thích + vài dòng cuối nhật ký của LẦN CHẠY NÀY"""
    try:
        with open(p_log, "rb") as f:
            f.seek(vi_tri)
            s = f.read().decode("utf-8", "replace")
    except OSError:
        s = ""
    dong = [l for l in s.splitlines() if l.strip()][-6:]
    t = s.lower()
    if any(x in t for x in ("10048", "address already in use", "errno 48", "errno 98", "only one usage of each socket")):
        ly = (f"cổng {cong} (đặt bằng biến môi trường STUDIO_PORT) đang bị chương trình khác chiếm. Bỏ biến STUDIO_PORT "
              "để Studio tự chọn cổng trống, hoặc đặt cổng khác" if CONG_EP else
              f"cổng {cong} vừa bị chương trình khác chiếm. Bấm lại lối tắt — Studio sẽ chọn cổng khác")
    elif any(x in t for x in ("modulenotfounderror", "importerror", "syntaxerror", "no such file")):
        ly = "bộ cài Studio thiếu hoặc hỏng tệp (lần cập nhật/cài trước có thể chưa xong)"
    elif "memoryerror" in t:
        ly = "máy không đủ bộ nhớ (RAM) — đóng bớt chương trình rồi mở lại"
    elif "permissionerror" in t or "access is denied" in t:
        ly = "Studio không có quyền ghi vào thư mục dữ liệu / bộ cài (phần mềm diệt virus có thể đang chặn)"
    else:
        ly = f"máy chủ Studio dừng ngay khi khởi động (mã thoát {ma})"
    return (f"Studio chưa mở được: {ly}.\n\n"
            + ("Dòng cuối trong nhật ký:\n" + "\n".join(x[:200] for x in dong) + "\n\n" if dong else "")
            + f"Cách xử lý: {LOI_CAI_LAI} Nhật ký: {p_log}")


def xoay_log(p, toi_da=2 * 1024 * 1024, giu=2):
    """1.2.21 (1h): server.log quá 2 MB → đổi tên .1 (.2), không để nhật ký phình vô hạn"""
    try:
        if os.path.isfile(p) and os.path.getsize(p) > toi_da:
            for i in range(giu, 0, -1):
                cu, moi = (p if i == 1 else f"{p}.{i - 1}"), f"{p}.{i}"
                if os.path.isfile(cu):
                    os.replace(cu, moi)
    except OSError:
        pass


def _py_an():
    """python của .venv dùng để chạy tiến trình con (pythonw → python.exe cùng thư mục: tiến trình con cần stdout/stderr thật)"""
    py = sys.executable
    if WIN and py.lower().endswith("pythonw.exe") and os.path.isfile(py[:-5] + ".exe"):
        py = py[:-5] + ".exe"
    return py


# ---- C-18 (đợt 2): lần cập nhật trước bị ngắt giữa lúc thay tệp (tắt máy, mất điện, tiến trình bị giết) để lại cờ
# SKILL/.dang-cap-nhat.json + bộ tệp nửa mới nửa cũ. Không gỡ trước khi server nạp mã thì toàn vẹn (ban_quyen.gac) khoá Studio
# «file … đã bị sửa — cài lại từ link chính chủ» và VERSION có thể đã là bản mới nên nút cập nhật không hiện — khách không tự
# thoát được. mo.py chạy `cap_nhat.py phuc-hoi` (có trần giờ) TRƯỚC khi bật server; lỗi thì vẫn bật Studio và báo câu của cap_nhat.
P_CO_CAP_NHAT = os.path.join(os.path.dirname(HERE), ".dang-cap-nhat.json")
CAP_NHAT_PY = os.path.join(os.path.dirname(HERE), "scripts", "cap_nhat.py")
CHO_PHUC_HOI = 300                           # giây — chép lại vài trăm tệp nhỏ; ổ HDD + diệt virus quét vẫn dư
MA_CAP_NHAT_DANG_BAN = 75                    # = cap_nhat.MA_DANG_BAN: một lượt cập nhật khác đang chạy (đang giữ khoá)
TIN_SAU_MO = []                              # câu báo hiện SAU khi cửa sổ đã mở (không chặn việc mở Studio)


def _phuc_hoi_cap_nhat(cho_toi_da=None):
    """còn cờ cập nhật dở → chạy `cap_nhat.py phuc-hoi`. → None (không có cờ / đã xử lý, mở tiếp) — lượt cập nhật khác ĐANG chạy
    thì bao_loi (không bật server trên bộ tệp đang bị thay). Không bao giờ chờ vô hạn, không nuốt lỗi im lặng."""
    if not os.path.exists(P_CO_CAP_NHAT):
        return None
    cho_toi_da = cho_toi_da or CHO_PHUC_HOI
    _nhat_ky(f"thấy cờ cập nhật dở {P_CO_CAP_NHAT} → chạy cap_nhat.py phuc-hoi trước khi bật Studio")
    if not os.path.isfile(CAP_NHAT_PY):
        chu = (f"Lần cập nhật trước chưa xong (còn cờ {P_CO_CAP_NHAT}) nhưng không thấy bộ cập nhật {CAP_NHAT_PY} để tự khôi phục. "
               f"Nếu Studio báo tệp bị sửa: {LOI_CAI_LAI}")
        _nhat_ky(chu)
        TIN_SAU_MO.append((chu, False))
        return None
    kw = dict(capture_output=True, stdin=subprocess.DEVNULL, timeout=cho_toi_da,
              env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1"))
    if WIN:
        kw["creationflags"] = 0x08000000                           # CREATE_NO_WINDOW
    try:
        r = subprocess.run([_py_an(), "-X", "utf8", CAP_NHAT_PY, "phuc-hoi"], cwd=os.path.dirname(HERE), **kw)
        ma, ra = r.returncode, ((r.stdout or b"") + b"\n" + (r.stderr or b"")).decode("utf-8", "replace")
    except subprocess.TimeoutExpired:                              # subprocess.run đã giết tiến trình con
        chu = (f"Studio đang tự khôi phục lần cập nhật dở nhưng quá {cho_toi_da} giây chưa xong (ổ cứng chậm hoặc phần mềm diệt virus "
               "đang giữ tệp) — đã dừng. Studio vẫn được mở; nếu Studio báo tệp bị sửa thì đóng Studio, đợi máy rảnh rồi mở lại lối tắt "
               f"(Studio tự làm tiếp). Vẫn không được: {LOI_CAI_LAI}")
        _nhat_ky(chu)
        TIN_SAU_MO.append((chu, False))
        return None
    except OSError as e:
        chu = f"Không chạy được bộ khôi phục cập nhật ({type(e).__name__}: {e}). Nếu Studio báo tệp bị sửa: {LOI_CAI_LAI}"
        _nhat_ky(chu)
        TIN_SAU_MO.append((chu, False))
        return None
    dong = [d.strip() for d in ra.splitlines() if d.strip() and not d.lstrip().startswith(("Traceback", "File \""))]
    _nhat_ky(f"cap_nhat.py phuc-hoi → mã {ma}: " + " ⏎ ".join(dong[-6:])[:1200])
    if ma == MA_CAP_NHAT_DANG_BAN:
        bao_loi("Studio đang được cập nhật (một lượt cập nhật khác đang chạy trên máy này). Đợi lượt đó xong — thường vài phút — "
                "rồi bấm lại lối tắt. Mở Studio lúc này có thể nạp bộ tệp đang chép dở.")
    khoi_phuc = [d for d in dong if d.startswith("ĐÃ KHÔI PHỤC")]
    if ma == 0 and khoi_phuc:
        TIN_SAU_MO.append(("Lần cập nhật Studio trước bị ngắt giữa chừng (tắt máy / mất điện). Studio đã tự quay về bản trước — "
                           f"{khoi_phuc[-1][len('ĐÃ KHÔI PHỤC'):].strip()} Hồ sơ, bài học, cấu hình giữ nguyên. Bấm «Cập nhật» trong "
                           "Studio để cài lại bản mới.", True))
        return None
    if ma == 0:                                                    # cờ thừa đã dọn (cài đã xong từ trước) — không cần làm phiền
        return None
    loi = [d for d in dong if d.startswith("DỪNG")] or dong[-3:] or [f"mã thoát {ma}"]
    TIN_SAU_MO.append((f"Lần cập nhật Studio trước bị ngắt giữa chừng và Studio chưa tự khôi phục được:\n{loi[-1][:600]}\n\n"
                       f"Studio vẫn được mở. Nếu Studio báo tệp bị sửa: {LOI_CAI_LAI} Nhật ký: {os.path.join(DATA, 'mo-studio.log')}",
                       False))
    return None


def bat(cho_toi_da=None):
    """bật server nếu Studio của mình chưa chạy. 1.2.23: chờ theo TRẠNG THÁI THẬT (tiến trình server còn sống thì chờ tới
    CHO_TOI_DA giây — bản cũ chỉ 8 s rồi thoát im lặng dưới pythonw), server chết sớm / cổng bận / quá hạn → hộp thoại rõ.
    Nhiều lần bấm cùng lúc → chỉ một lần bật (khoá .mo-khoa), các lần sau chờ."""
    cho_toi_da = cho_toi_da or CHO_TOI_DA
    if dang_chay():
        lech = lech_ban(CONG)                                      # T2-16: server cũ chạy trên tệp mới → tắt rồi bật bản mới
        if not lech or not _thay_ban_cu(CONG, lech):
            return
    os.makedirs(DATA, exist_ok=True)
    if not _lay_khoa_mo(cho_toi_da + 30):
        if dang_chay():
            return
        bao_loi("Studio đang được một lần mở khác khởi động nhưng quá lâu chưa xong. Đợi 1 phút rồi bấm lại lối tắt; "
                f"vẫn không được: {LOI_CAI_LAI} Nhật ký: {os.path.join(DATA, 'server.log')}")
    try:
        if dang_chay():                                            # lần mở khác vừa bật xong trong lúc mình chờ khoá
            return
        _phuc_hoi_cap_nhat()                                       # C-18: gỡ lần cập nhật dở TRƯỚC khi server nạp mã
        try:
            cong, san = chon_cong()
        except LoiMo as e:
            bao_loi(f"Studio chưa mở được: {e}")
        _dat_cong(cong)
        if san:
            lech = lech_ban(cong)                                  # T2-16: Studio của mình ở cổng nhớ / cổng gốc nhưng bản cũ
            if lech and _thay_ban_cu(cong, lech):
                try:
                    cong, san = chon_cong()
                except LoiMo as e:
                    bao_loi(f"Studio chưa mở được: {e}")
                _dat_cong(cong)
        if san:
            _ghi_cong(cong)
            return
        p_log = os.path.join(DATA, "server.log")
        xoay_log(p_log)
        lenh = [_py_an(), SERVER_PY]
        with open(p_log, "ab") as log:
            vi_tri = log.tell()
            kw = dict(stdout=log, stderr=log, stdin=subprocess.DEVNULL, close_fds=True,
                      env=_env_server(cong))
            if WIN:
                p = subprocess.Popen(lenh, creationflags=0x00000200 | 0x08000000, **kw)  # nhóm tiến trình mới + console ẩn
            else:
                p = subprocess.Popen(lenh, start_new_session=True, **kw)
        _ghi_pid(cong, p.pid)                                      # A-18 vòng 3: nhận ra Studio của mình khi nó bận, không bật thêm
        het = time.time() + cho_toi_da
        while True:
            time.sleep(0.2)
            if dang_chay():
                _ghi_cong(cong)
                if cong != CONG_GOC and not CONG_EP:
                    _nhat_ky(f"cổng {CONG_GOC} bận → Studio chạy ở cổng {cong}")
                return
            ma = p.poll()
            if ma is not None:
                _xoa_pid(cong)
                time.sleep(0.3)                                    # để dòng lỗi cuối kịp xuống nhật ký
                bao_loi(_ly_do_chet(p_log, vi_tri, ma, cong))
            if time.time() > het:
                bao_loi(f"Studio khởi động quá {cho_toi_da} giây mà chưa xong (máy đang bận, ổ cứng chậm hoặc phần mềm diệt virus "
                        "đang quét). Máy chủ Studio vẫn đang khởi động nền — đợi thêm 1 phút rồi bấm lại lối tắt.\n\n"
                        f"Vẫn không được: {LOI_CAI_LAI} Nhật ký: {p_log}")
    finally:
        _tra_khoa_mo()


def tat(cho_toi_da=20):
    """1.2.21: /api/tat của server tắt sạch (cây tiến trình việc, kho, daemon lời, trình duyệt lớp web) rồi mới dừng — chờ tới 20 s.
    1.2.23 (A-18): tìm Studio CỦA MÌNH ở MỌI cổng có thể (cổng hiện tại, cổng nhớ cong.json, cổng gốc 4777) — Studio chạy ở cổng
    dự phòng cũng tắt được (bộ cài gọi `mo.py --tat` trước khi chép đè); không gửi lệnh tắt cho Studio của tài khoản khác.
    → danh sách cổng VẪN còn Studio của mình sau hạn chờ ([] = đã tắt hết / không có gì để tắt)."""
    def con_chay(c):                                               # A-18 vòng 3: Studio của mình đang bận (ping chậm) cũng tính
        ai = cua_ai(c)
        return ai == "minh" or (ai is None and _minh_dang_ban(c))
    ds = [c for c in _cac_cong_cua_minh() if con_chay(c)]
    for c in ds:
        try:
            _MO_KHONG_PROXY.open(urllib.request.Request(f"http://127.0.0.1:{c}/api/tat", data=b"{}", method="POST",
                                                        headers={"Content-Type": "application/json"}), timeout=5).close()
        except Exception as e:                                     # server bận trả lời quá 5 s vẫn có thể đang tắt → vẫn chờ
            _nhat_ky(f"gửi lệnh tắt cho Studio ở cổng {c} lỗi: {type(e).__name__}: {e}")
    het = time.time() + cho_toi_da
    con = ds
    while con and time.time() < het:
        time.sleep(0.5)
        con = [c for c in con if con_chay(c)]
    for c in ds:
        if c not in con:
            _xoa_pid(c)
    if con:
        _nhat_ky(f"Studio vẫn chạy ở cổng {', '.join(map(str, con))} sau {cho_toi_da} giây chờ tắt")
    return con


def cua_so():
    """Cửa sổ app riêng (Edge/Chrome --app), không có thì trình duyệt mặc định."""
    ung = []
    if WIN:
        for g in (os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", ""),
                  os.environ.get("LOCALAPPDATA", "")):
            ung += [os.path.join(g, "Microsoft", "Edge", "Application", "msedge.exe"),
                    os.path.join(g, "Google", "Chrome", "Application", "chrome.exe")]
    elif sys.platform == "darwin":
        ung += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    for exe in ung:
        if exe and os.path.isfile(exe):
            p = subprocess.Popen([exe, f"--app={URL}", "--window-size=1480,920", "--no-first-run",
                                  "--disk-cache-size=52428800",                     # 1.2.21 (1h): cache trình duyệt ≤ 50 MB (máy anh đo 0,7 GB)
                                  f"--user-data-dir={os.path.join(DATA, 'cua-so')}"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:                                                                    # 1.2.21: tiến trình con có chủ — ghi PID
                with open(os.path.join(DATA, "cua-so.pid"), "w", encoding="utf-8") as f:
                    f.write(str(p.pid))
            except OSError:
                pass
            return
    import webbrowser
    webbrowser.open(URL)


# ---- 1.2.23 (A-24): bộ mở KHÔNG dùng VBScript. Windows đang loại bỏ dần VBScript (tính năng tuỳ chọn, máy công ty tắt sẵn) — khi đó
# lối tắt wscript + mo_studio.vbs chết ("There is no script engine for file extension .vbs"). mo.py kiểm VBScript chạy được thật không
# (cscript chạy một tệp .vbs nhỏ); không được thì lối tắt trỏ BỘ MỞ POWERSHELL do mo.py sinh ra ở DATA\bo-mo-studio.ps1 (cùng logic tự
# chữa với mo_studio.vbs: .venv mất gốc → tìm Python 3.12 khác / uv python install 3.12 có trần 15 phút + khoá chạy trùng chung với
# bộ mở VBS → studio\sua_venv.py trỏ lại gốc → mở Studio; lỗi → hộp thoại chỉ tới bộ cài thật). Tệp sinh ra, không nằm trong gói.
DAU_BO_MO_PS1 = "STUDIO-BO-MO-TU-CHUA-WIN-PS v1"
P_BO_MO_PS1 = os.path.join(DATA, "bo-mo-studio.ps1")

_MAU_BO_MO_PS1 = r'''# GENoS Studio — bộ mở tự chữa cho Windows KHÔNG có VBScript. Do studio/mo.py tạo; Studio tự viết lại khi cần — không sửa tay.
# __DAU__
$ErrorActionPreference = 'Continue'
$SK = '__SK__'
$PY = Join-Path $SK '.venv\Scripts\python.exe'
$PYW = Join-Path $SK '.venv\Scripts\pythonw.exe'
$MO = Join-Path $SK 'studio\mo.py'
$SUA = Join-Path $SK 'studio\sua_venv.py'
$NKD = Join-Path $env:USERPROFILE '.studio-edit-video'
$NK = Join-Path $NKD 'mo-studio-nhat-ky.txt'
$UVLOG = Join-Path $NKD 'uv-python.log'
$KHOA = Join-Path $env:TEMP 'studio-mo-tu-chua.khoa'
$CAI_LAI = 'Cách sửa: mở thư mục bộ cài Studio đã tải về (link tải trong thư giao hàng) và chạy lại tệp «CAI DAT - Windows.cmd» — bộ cài tự làm tiếp phần còn thiếu, không mất dữ liệu.'
$THU = ($env:STUDIO_MO_THU -eq '1')

function Ghi([string]$t) {
  try {
    New-Item -ItemType Directory -Force -Path $NKD | Out-Null
    Add-Content -LiteralPath $NK -Value ((Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + ' · [ps1] ' + $t) -Encoding UTF8
  } catch {}
}
function Bao([string]$t) {
  Ghi ('BÁO ' + $t)
  if ($THU) { return }
  try { Add-Type -AssemblyName System.Windows.Forms; [void][System.Windows.Forms.MessageBox]::Show($t, 'GENoS Studio', 'OK', 'Error') } catch {}
}
function Tin([string]$t) {
  Ghi ('TIN ' + $t)
  if ($THU) { return }
  try { [void](New-Object -ComObject WScript.Shell).Popup($t, 8, 'GENoS Studio', 64) } catch {}
}
function ChayDuoc([string]$p) {
  if (-not $p -or -not (Test-Path -LiteralPath $p)) { return $false }
  try {
    & $p -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)' 2>$null | Out-Null
    return ($LASTEXITCODE -eq 0)
  } catch { return $false }
}
function TimGoc {
  $ds = @()
  foreach ($d in @($env:UV_PYTHON_INSTALL_DIR, (Join-Path $env:APPDATA 'uv\python'))) {
    if ($d -and (Test-Path -LiteralPath $d)) {
      $ds += @(Get-ChildItem -LiteralPath $d -Directory -ErrorAction SilentlyContinue |
               Where-Object { $_.Name -like 'cpython-3.12*' -and $_.Name -notlike '*freethreaded*' } |
               Sort-Object Name -Descending | ForEach-Object { Join-Path $_.FullName 'python.exe' })
    }
  }
  $ds += (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe')
  foreach ($c in $ds) { if (ChayDuoc $c) { return $c } }
  return $null
}
function TimUv {
  foreach ($p in @((Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links\uv.exe'), (Join-Path $env:USERPROFILE '.local\bin\uv.exe'),
                   (Join-Path $env:USERPROFILE '.cargo\bin\uv.exe'))) {
    if (Test-Path -LiteralPath $p) { return $p }
  }
  $c = Get-Command uv -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($c) { return $c.Source }
  return $null
}

if (-not (Test-Path -LiteralPath $MO)) {
  Bao ("Không thấy Studio ở " + $SK + " (thư mục đã bị chuyển hoặc xoá).`r`n`r`n" + $CAI_LAI); exit 1
}
if (-not (Test-Path -LiteralPath $PY)) {
  Bao ("Studio chưa cài xong môi trường Python trên máy này.`r`n`r`n" + $CAI_LAI); exit 1
}
if (-not (ChayDuoc $PY)) {
  Ghi 'môi trường Python (.venv) mất gốc — tự chữa'
  $goc = TimGoc
  if (-not $goc) {
    if (Test-Path -LiteralPath $KHOA) {
      $tuoi = ((Get-Date) - (Get-Item -LiteralPath $KHOA).LastWriteTime).TotalMinutes
      if ($tuoi -lt 20) {
        Bao 'Studio đang tự sửa môi trường Python ở một lần mở khác (đang tải Python 3.12). Chờ vài phút — Studio sẽ tự mở, không cần bấm lại.'
        exit 0
      }
      Remove-Item -LiteralPath $KHOA -Force -ErrorAction SilentlyContinue
    }
    $uv = TimUv
    if (-not $uv) {
      Bao ("Studio không mở được: môi trường Python mất gốc và máy không có uv để tự cài Python 3.12.`r`n`r`n" + $CAI_LAI + "`r`n`r`nNhật ký: " + $NK); exit 1
    }
    try { Set-Content -LiteralPath $KHOA -Value $PID -Encoding ASCII } catch {}
    try {
      New-Item -ItemType Directory -Force -Path $NKD | Out-Null
      $p = Start-Process -FilePath $uv -ArgumentList @('python', 'install', '3.12') -NoNewWindow -PassThru -RedirectStandardError $UVLOG
    } catch {
      Remove-Item -LiteralPath $KHOA -Force -ErrorAction SilentlyContinue
      Bao ("Studio không chạy được uv để tải Python 3.12 (" + $_.Exception.Message + ").`r`n`r`n" + $CAI_LAI); exit 1
    }
    Tin 'Studio đang sửa môi trường Python: tải Python 3.12 (~30 MB, vài phút tuỳ mạng). Cửa sổ Studio sẽ tự mở khi xong — không cần bấm lại lối tắt.'
    if (-not $p.WaitForExit(900000)) {
      Bao ("Tải Python 3.12 đã quá 15 phút (mạng chậm) — Studio vẫn tải tiếp ở nền. Mở lại lối tắt sau ít phút. Nếu vẫn báo lỗi: " + $CAI_LAI + "`r`n`r`nNhật ký: " + $UVLOG)
      exit 1
    }
    Remove-Item -LiteralPath $KHOA -Force -ErrorAction SilentlyContinue
    $goc = TimGoc
    Ghi ('uv python install 3.12 → ' + $(if ($goc) { 'thấy ' + $goc } else { 'chưa thấy Python 3.12' }))
    if (-not $goc) {
      Bao ("Studio không tự tải được Python 3.12 (kiểm tra mạng / proxy).`r`n`r`n" + $CAI_LAI + "`r`n`r`nNhật ký: " + $UVLOG); exit 1
    }
  }
  try {
    $env:PYTHONUTF8 = '1'
    & $goc $SUA 2>&1 | ForEach-Object { Ghi ('sua_venv: ' + $_) }
  } catch { Ghi ('sua_venv lỗi: ' + $_.Exception.Message) }
  if (-not (ChayDuoc $PY)) {
    Bao ("Studio không tự chữa được môi trường Python (.venv).`r`n`r`n" + $CAI_LAI + "`r`n`r`nNhật ký: " + $NK); exit 1
  }
  Ghi ('TỰ CHỮA .venv → ' + $goc)
}
if ($THU) { Ghi 'THỬ: mở'; exit 0 }
$exe = $(if (Test-Path -LiteralPath $PYW) { $PYW } else { $PY })
Start-Process -FilePath $exe -ArgumentList ('"' + $MO + '"') -WorkingDirectory (Split-Path -LiteralPath $MO)
'''


def noi_dung_bo_mo_ps1(skill=None):
    """→ nội dung bộ mở PowerShell tự chữa cho skill ở `skill` (mặc định: skill chứa tệp này)"""
    sk = (skill or os.path.dirname(HERE)).replace("'", "''")             # chuỗi PowerShell nháy đơn: ' → ''
    return _MAU_BO_MO_PS1.replace("__DAU__", DAU_BO_MO_PS1).replace("__SK__", sk).replace("\r\n", "\n").replace("\n", "\r\n")


def ghi_bo_mo_ps1(p=None, skill=None):
    """ghi bộ mở PowerShell (UTF-8 CÓ BOM — PowerShell 5.1 đọc tệp không BOM theo bảng mã ANSI, vỡ chữ có dấu) nếu khác nội dung
    hiện có. → đường dẫn tệp"""
    p = p or P_BO_MO_PS1
    moi = b"\xef\xbb\xbf" + noi_dung_bo_mo_ps1(skill).encode("utf-8")
    try:
        with open(p, "rb") as f:
            if f.read() == moi:
                return p
    except OSError:
        pass
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tam = f"{p}.{os.getpid()}.tam"
    with open(tam, "wb") as f:
        f.write(moi)
    os.replace(tam, p)
    return p


def _vbs_chay_duoc():
    """Windows: VBScript chạy được thật không (cscript chạy tệp .vbs nhỏ trả mã 7). wscript.exe còn mà engine VBScript đã gỡ
    (tính năng tuỳ chọn bị bỏ / chính sách công ty) → False."""
    if not WIN:
        return False
    s32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
    cs, ws = os.path.join(s32, "cscript.exe"), os.path.join(s32, "wscript.exe")
    if not (os.path.isfile(cs) and os.path.isfile(ws)):
        return False
    import tempfile
    try:
        fd, p = tempfile.mkstemp(prefix="studio-thu-vbs-", suffix=".vbs")
        with os.fdopen(fd, "w", encoding="ascii") as f:
            f.write("WScript.Quit 7\r\n")
    except OSError:
        return os.path.isfile(os.path.join(s32, "vbscript.dll"))
    try:
        r = subprocess.run([cs, "//nologo", "//B", "//E:vbscript", p], capture_output=True, timeout=15, creationflags=0x08000000)
        return r.returncode == 7
    except Exception:
        return False
    finally:
        try:
            os.remove(p)
        except OSError:
            pass


def _lenh_loi_tat_win(vbs_duoc=None):
    """→ (TargetPath, Arguments) cho lối tắt Windows: bộ mở VBS nếu VBScript chạy được, không thì bộ mở PowerShell (A-24),
    cùng lắm pythonw + mo.py (không tự chữa được .venv nhưng vẫn mở được Studio)"""
    if python_da_chon():
        external_start = os.path.join(os.path.dirname(os.path.dirname(HERE)), "start.bat")
        if os.path.isfile(external_start):
            return external_start, ""
        raise RuntimeError("Thiếu start.bat của môi trường đã chọn; tải đầy đủ repository trước khi tạo lối tắt.")
    vbs = os.path.join(HERE, "mo_studio.vbs")
    s32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
    if vbs_duoc is None:
        vbs_duoc = _vbs_chay_duoc()
    if vbs_duoc and os.path.isfile(vbs):
        return os.path.join(s32, "wscript.exe"), f'"{vbs}"'
    try:
        ps1 = ghi_bo_mo_ps1()
        psh = os.path.join(s32, "WindowsPowerShell", "v1.0", "powershell.exe")
        return (psh if os.path.isfile(psh) else "powershell.exe"), \
            f'-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "{ps1}"'
    except OSError as e:
        _nhat_ky(f"không ghi được bộ mở PowerShell {P_BO_MO_PS1}: {e} — lối tắt trỏ thẳng pythonw")
    py = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return (py if os.path.isfile(py) else sys.executable), f'"{os.path.abspath(__file__)}"'


def _lnk_trong():
    """phần đầu chuẩn (76 byte, MS-SHLLINK) của một .lnk rỗng — Shell.Application mở được rồi điền đích/đối số Unicode"""
    import base64, struct, uuid
    clsid = uuid.UUID("00021401-0000-0000-C000-000000000046").bytes_le
    return base64.b64encode(struct.pack("<I16sIIQQQIiIHHII", 0x4C, clsid, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0)).decode("ascii")


_LNK_TRONG_B64 = _lnk_trong()
# điền một .lnk có sẵn ($env:DIR / $env:TEN) bằng ShellLinkObject: đích PY, đối số ARGS, thư mục WD, biểu tượng ICO (Unicode đầy đủ)
_PS_DIEN_LNK = ("$l=(New-Object -ComObject Shell.Application).NameSpace($env:DIR).ParseName($env:TEN).GetLink;"
                "$l.Path=$env:PY;$l.Arguments=$env:ARGS;$l.WorkingDirectory=$env:WD;$l.Description='GENoS Studio';"
                "$l.SetIconLocation($env:ICO,0);$l.Save()")


def _ps_loi_tat(thu_muc="[Environment]::GetFolderPath('Desktop')"):
    """lệnh PowerShell tạo <thư mục>/Studio-2-CapCut.lnk (đích $env:PY, đối số $env:ARGS…) rồi in thư mục"""
    return ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;$d=" + thu_muc + ";"
            "[IO.File]::WriteAllBytes((Join-Path $d 'GENoS-Studio.lnk'),[Convert]::FromBase64String($env:LNK0));"
            + _PS_DIEN_LNK.replace("$env:DIR", "$d").replace("$env:TEN", "'GENoS-Studio.lnk'") + ";$d")


def loi_tat():
    if WIN:
        # 1.2.12: lối tắt chạy BỘ MỞ TỰ CHỮA (wscript + mo_studio.vbs) — không trỏ thẳng pythonw của .venv: uv nâng/gỡ bản
        # Python 3.12.x là .venv mất gốc → "Python Launcher is sorry to say… No Python at …". Bộ mở tự trỏ lại rồi mở Studio.
        # 1.2.23 (A-24): máy không chạy được VBScript → bộ mở PowerShell (_lenh_loi_tat_win).
        py, args = _lenh_loi_tat_win()
        ico = os.path.join(HERE, "web", "studio.ico")
        # A-24 vòng 3: Shell.Application (IShellLinkW, Unicode) thay WScript.Shell — WScript.Shell lưu Arguments theo bảng mã ANSI
        # (đã thử: thư mục người dùng tên "Nguyễn…" → "Ngu?n") và KHÔNG lưu được .lnk vào thư mục có ký tự ngoài cp1252 → lối tắt hỏng với
        # tên người dùng tiếng Việt. Tạo tệp .lnk rỗng (chỉ phần đầu chuẩn) rồi điền bằng ShellLinkObject.
        env = dict(os.environ, PY=py, ARGS=args,
                   WD=os.path.dirname(os.path.dirname(HERE)) if python_da_chon() else HERE,
                   ICO=ico, LNK0=_LNK_TRONG_B64)
        r = subprocess.run(["powershell", "-NoProfile", "-Command", _ps_loi_tat()], env=env, check=True, capture_output=True, timeout=120)
        desk = r.stdout.decode("utf-8", "replace").strip().splitlines()[-1]
        dich = os.path.join(desk, "GENoS Studio.lnk")
        os.replace(os.path.join(desk, "GENoS-Studio.lnk"), dich)
        return dich
    # 1.2.23 (A-20): macOS — lối tắt là BỘ MỞ TỰ CHỮA (như mo_studio.vbs của Windows), không trỏ thẳng .venv/bin/python
    # (uv gỡ/nâng bản vá 3.12 → symlink gãy → Terminal chỉ báo "No such file", Studio không mở, không tự sửa).
    # Linux: bỏ — Linux chưa hỗ trợ (quyết định 14/11); vẫn ghi cùng tệp .command để không nổ, không làm .desktop.
    desk = os.path.expanduser("~/Desktop")
    os.makedirs(desk, exist_ok=True)
    p = os.path.join(desk, TEN_LOI_TAT_MAC)
    _ghi_loi_tat_mac(p)
    return p


TEN_LOI_TAT_MAC = "GENoS Studio.command"
TEN_LOI_TAT_WIN = "GENoS Studio.lnk"                  # gói khách: dong_goi_phat_hanh.THAY đổi thành «GENoS Studio.lnk»
TEN_LOI_TAT_CU = ("Studio dựng video.lnk", "Studio dựng video.command")      # 1.4.1: tên trước khi đổi thương hiệu GENoS


def doi_ten_loi_tat_genos():
    """1.4.1: lối tắt tên cũ «Studio dựng video» ở Desktop / menu Start → đổi sang tên mới (giữ đích, biểu tượng), rồi làm mới bộ nhớ
    biểu tượng của Windows để logo GENoS mới hiện ngay. Chạy MỘT lần (dấu .loi-tat-genos). Không đụng lối tắt ghim ở thanh tác vụ
    (đổi tên tệp ghim làm Windows mất ghim). → số lối tắt đã đổi tên / dọn.
    1.4.2 (L08-10): cài mới đè lên máy có lối tắt cũ — bộ cài tạo «GENoS Studio» TRƯỚC, nên bước đổi tên thấy đích đã có và bỏ qua →
    Desktop còn hai lối tắt. Nay: đích tên mới đã có thì XOÁ lối tắt tên cũ, CHỈ khi nó trỏ tới Studio (_la_loi_tat_studio).
    Dấu chạy-một-lần đổi sang .loi-tat-genos-2 để máy 1.4.1 đã dính lỗi (dấu cũ đã ghi) được dọn một lần."""
    dau = os.path.join(DATA, ".loi-tat-genos-2")
    if os.path.exists(dau):
        return 0
    moi = TEN_LOI_TAT_WIN if WIN else TEN_LOI_TAT_MAC
    ds = [os.path.expanduser("~/Desktop"), os.path.join(os.path.expanduser("~"), "OneDrive", "Desktop")]
    if WIN:
        ad = os.environ.get("APPDATA", "")
        ds.append(os.path.join(ad, "Microsoft", "Windows", "Start Menu", "Programs"))
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command", "[Environment]::GetFolderPath('Desktop')"], capture_output=True,
                               timeout=20, creationflags=0x08000000)
            dk = r.stdout.decode("utf-8", "replace").strip().splitlines()
            if dk and dk[-1]:
                ds.insert(0, dk[-1])
        except Exception:
            pass
    n = 0
    for d in dict.fromkeys(ds):
        for cu in TEN_LOI_TAT_CU:
            a, b = os.path.join(d, cu), os.path.join(d, moi)
            if os.path.splitext(cu)[1] != os.path.splitext(moi)[1] or not os.path.isfile(a) or a == b:
                continue
            if os.path.exists(b):                          # L08-10: đã có lối tắt tên mới → dọn lối tắt tên cũ (nếu là của Studio)
                if not _la_loi_tat_studio(a):
                    continue
                try:
                    os.remove(a)
                    n += 1
                except OSError as e:
                    _nhat_ky(f"không xoá được lối tắt tên cũ {a}: {e}")
                continue
            try:
                os.replace(a, b)
                n += 1
            except OSError as e:
                _nhat_ky(f"không đổi tên được lối tắt {a}: {e}")
    if WIN:
        try:                                               # Windows 10/11: làm mới bộ nhớ biểu tượng (logo mới hiện ngay ở Desktop)
            subprocess.run(["ie4uinit.exe", "-show"], capture_output=True, timeout=30, creationflags=0x08000000)
        except Exception:
            pass
    try:
        os.makedirs(DATA, exist_ok=True)
        with open(dau, "w", encoding="utf-8") as f:
            f.write(f"{int(time.time())} {n}")
    except OSError:
        pass
    return n


# L08-10: dấu hiệu một lối tắt (.lnk / .command) là của Studio — bộ mở VBS / PowerShell / mo.py (mọi bản), hoặc bộ mở tự chữa Mac.
# .lnk lưu đối số / thư mục làm việc dạng UTF-16LE (Shell.Application / WScript.Shell) và có thể cả bản ANSI trong LinkInfo → tìm cả hai.
_DAU_LOI_TAT_STUDIO = ("mo_studio.vbs", "bo-mo-studio.ps1", "studio\\mo.py", "studio/mo.py", "STUDIO-BO-MO-TU-CHUA-MAC")


def _la_loi_tat_studio(p):
    """→ True khi tệp lối tắt `p` trỏ tới Studio (đọc byte, không chạy gì). Không đọc được / không nhận ra → False (không xoá)."""
    try:
        with open(p, "rb") as f:
            b = f.read(256 * 1024)
    except OSError:
        return False
    thap = b.lower()
    for dau in _DAU_LOI_TAT_STUDIO:
        for ma in ("utf-16-le", "utf-8"):
            if dau.lower().encode(ma) in thap:
                return True
    return False


DAU_LOI_TAT_MAC = "STUDIO-BO-MO-TU-CHUA-MAC v1"

# Bộ mở tự chữa macOS. {SK} = đường dẫn skill đã shlex.quote. Logic như studio/sua_venv.py + mo_studio.vbs:
# .venv/bin/python không chạy được → tìm Python 3.12 khác còn trên máy (thư mục 3.12 cố định của uv trước, rồi bản vá, rồi
# Homebrew / python.org) → thiếu hẳn thì `uv python install 3.12` (tối đa 10 phút, có dòng tiến độ) → trỏ lại symlink
# .venv/bin/python + home trong pyvenv.cfg (ghi nguyên tử) → chạy mo.py. Không chữa được → hộp thoại tiếng Việt (osascript).
_MAU_LOI_TAT_MAC = r'''#!/bin/bash
# GENoS Studio — bộ mở tự chữa cho macOS. Do studio/mo.py --loi-tat tạo; Studio tự viết lại khi cần — không sửa tay.
# __DAU__
SK=__SK__
VENV="$SK/.venv"; PY="$VENV/bin/python"; MO="$SK/studio/mo.py"
NK="${STUDIO_DATA:-$HOME/.studio-edit-video}/mo-studio.log"

bao() {
  echo "$1" >&2
  mkdir -p "$(dirname "$NK")" 2>/dev/null && echo "$(date '+%Y-%m-%d %H:%M:%S') · $1" >> "$NK" 2>/dev/null
  if command -v osascript >/dev/null 2>&1; then
    osascript -e 'on run argv' -e 'display dialog (item 1 of argv) buttons {"OK"} default button 1 with title "GENoS Studio" with icon stop' -e 'end run' "$1" >/dev/null 2>&1
  fi
}
chay_duoc() { [ -x "$1" ] && "$1" -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)' >/dev/null 2>&1; }
tim_goc() {
  local d c
  for d in "${UV_PYTHON_INSTALL_DIR:-}" "$HOME/.local/share/uv/python"; do
    [ -n "$d" ] && [ -d "$d" ] || continue
    for c in "$d"/cpython-3.12-*/bin/python3.12 "$d"/cpython-3.12.*/bin/python3.12; do
      case "$c" in *freethreaded*) continue ;; esac
      chay_duoc "$c" && { echo "$c"; return 0; }
    done
  done
  for c in /opt/homebrew/opt/python@3.12/bin/python3.12 /usr/local/opt/python@3.12/bin/python3.12 \
           /Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12; do
    chay_duoc "$c" && { echo "$c"; return 0; }
  done
  return 1
}
tim_uv() {
  local u
  for u in "$(command -v uv 2>/dev/null)" "$HOME/.local/bin/uv" /opt/homebrew/bin/uv /usr/local/bin/uv "$HOME/.cargo/bin/uv"; do
    [ -n "$u" ] && [ -x "$u" ] && { echo "$u"; return 0; }
  done
  return 1
}

if [ ! -f "$MO" ]; then
  bao "Không thấy Studio ở $SK (thư mục đã bị chuyển hoặc xoá). Chạy lại “CAI DAT - Mac.command” trong bộ cài."; exit 1
fi
if [ ! -d "$VENV" ]; then
  bao "Studio chưa cài xong (thiếu môi trường Python .venv). Chạy lại “CAI DAT - Mac.command” trong bộ cài."; exit 1
fi
if ! chay_duoc "$PY"; then
  echo "Studio: môi trường Python mất gốc (thường do uv nâng/gỡ bản Python 3.12) — đang tự chữa…"
  GOC="$(tim_goc)"
  if [ -z "$GOC" ]; then
    UV="$(tim_uv)"
    if [ -n "$UV" ]; then
      echo "Đang tải Python 3.12 (cần mạng, tối đa 10 phút)…"
      "$UV" python install 3.12 &
      PID=$!; N=0
      while kill -0 "$PID" 2>/dev/null; do
        sleep 1; N=$((N + 1))
        if [ $((N % 15)) -eq 0 ]; then echo "  … vẫn đang tải ($N giây)"; fi
        if [ "$N" -ge 600 ]; then kill "$PID" 2>/dev/null; echo "  quá 10 phút — dừng tải"; break; fi
      done
      wait "$PID" 2>/dev/null
      GOC="$(tim_goc)"
    fi
  fi
  if [ -z "$GOC" ]; then
    bao "Studio không mở được: máy thiếu Python 3.12 và không tự cài được (kiểm tra mạng). Chạy lại “CAI DAT - Mac.command” trong thư mục bộ cài đã tải về (bộ cài tự làm tiếp phần còn thiếu, không mất dữ liệu)."
    exit 1
  fi
  ln -sfn "$GOC" "$VENV/bin/python" || { bao "Studio không ghi được vào $VENV/bin (quyền thư mục). Chạy lại “CAI DAT - Mac.command”."; exit 1; }
  for n in python3 python3.12; do
    if [ -L "$VENV/bin/$n" ] && [ ! -e "$VENV/bin/$n" ]; then ln -sfn python "$VENV/bin/$n"; fi
  done
  "$GOC" - "$VENV/pyvenv.cfg" "$(dirname "$GOC")" <<'PYEOF'
import os, re, sys
p, home = sys.argv[1], sys.argv[2]
try:
    s = open(p, encoding="utf-8").read()
except OSError:
    s = ""
if re.search(r"(?m)^\s*home\s*=", s):
    s = re.sub(r"(?m)^(\s*home\s*=\s*).*$", lambda m: m.group(1) + home, s)
else:
    s = "home = " + home + "\n" + s
tam = p + ".tam"
with open(tam, "w", encoding="utf-8", newline="\n") as f:
    f.write(s)
    f.flush()
    os.fsync(f.fileno())
os.replace(tam, p)
PYEOF
  if ! chay_duoc "$PY"; then
    bao "Studio không tự chữa được môi trường Python (.venv). Chạy lại “CAI DAT - Mac.command” trong bộ cài."; exit 1
  fi
  mkdir -p "$(dirname "$NK")" 2>/dev/null && echo "$(date '+%Y-%m-%d %H:%M:%S') · TỰ CHỮA .venv → $GOC" >> "$NK" 2>/dev/null
fi
exec "$PY" "$MO" "$@"
'''


def noi_dung_loi_tat_mac(skill=None):
    """→ nội dung bộ mở tự chữa (.command) cho skill ở `skill` (mặc định: skill chứa tệp này)"""
    import shlex
    sk = skill or os.path.dirname(HERE)
    return _MAU_LOI_TAT_MAC.replace("__DAU__", DAU_LOI_TAT_MAC).replace("__SK__", shlex.quote(sk))


def _ghi_loi_tat_mac(p, skill=None):
    tam = p + ".tam"
    with open(tam, "w", encoding="utf-8", newline="\n") as f:
        f.write(noi_dung_loi_tat_mac(skill))
    os.chmod(tam, 0o755)
    os.replace(tam, p)


def _doi_loi_tat_mac(thu_muc=None):
    """1.2.23 (A-20): lối tắt .command kiểu cũ (trỏ thẳng <python> + studio/mo.py của skill này) hoặc bộ mở cũ hơn bản hiện tại
    ở Desktop → viết lại thành bộ mở tự chữa (giữ tên tệp). Không đụng tệp .command không trỏ tới mo.py của skill này. → số tệp đã đổi"""
    mo_py = os.path.join(HERE, "mo.py")
    moi = noi_dung_loi_tat_mac()
    n = 0
    for d in (thu_muc or [os.path.expanduser("~/Desktop")]):
        try:
            ds = [f for f in os.listdir(d) if f.endswith(".command")]
        except OSError:
            continue
        for f in ds:
            p = os.path.join(d, f)
            try:
                with open(p, encoding="utf-8") as g:
                    s = g.read(64 * 1024)
            except (OSError, ValueError):
                continue
            cu = f'"{mo_py}"' in s and DAU_LOI_TAT_MAC not in s and s.count("\n") <= 4     # dạng 1.2.22: 2 dòng, trỏ thẳng python
            loi_thoi = DAU_LOI_TAT_MAC.split(" v")[0] in s and s != moi and os.path.dirname(HERE) in s
            if cu or loi_thoi:
                try:
                    _ghi_loi_tat_mac(p)
                    n += 1
                except OSError as e:
                    print(f"không viết lại được lối tắt {p}: {e}", file=sys.stderr)
    return n


def doi_loi_tat_cu(thu_muc=None):
    """1.2.12: lối tắt kiểu cũ (trỏ thẳng pythonw + studio\\mo.py) ở Desktop / Start Menu / ghim Taskbar → SỬA TẠI CHỖ sang bộ mở
    tự chữa (giữ tên, giữ ghim). Chỉ làm khi .venv của skill có thật — máy khách đã tự sửa bằng Python hệ thống (không .venv)
    thì để nguyên lối tắt đang chạy được. Một lần (dấu ~/.studio-edit-video/.loi-tat-tu-chua). → số lối tắt đã đổi
    1.2.23 (A-20): macOS — đổi .command kiểu cũ ở Desktop sang bộ mở tự chữa (mỗi lần mở Studio kiểm, rẻ: chỉ đọc vài tệp)."""
    if python_da_chon():
        return 0
    if not WIN:
        if sys.platform == "darwin":
            return _doi_loi_tat_mac(thu_muc)
        return 0                                    # Linux: bỏ — Linux chưa hỗ trợ
    # 1.2.23 (A-24): dấu ghi CHẾ ĐỘ bộ mở (vbs / ps1). Mỗi lần mở Studio kiểm lại VBScript (một lệnh cscript ~0,1 s): Windows gỡ
    # VBScript sau khi đã đổi lối tắt sang bộ mở VBS → đổi tiếp sang bộ mở PowerShell (và ngược lại). Dấu cũ "ok N" = chế độ vbs.
    dau = os.path.join(DATA, ".loi-tat-tu-chua")
    mac_dinh = thu_muc is None
    skill = os.path.dirname(HERE)
    pyw = os.path.join(skill, ".venv", "Scripts", "pythonw.exe")
    if not os.path.isfile(pyw):
        return 0
    vbs_duoc = _vbs_chay_duoc()
    che_do = "vbs" if vbs_duoc and os.path.isfile(os.path.join(HERE, "mo_studio.vbs")) else "ps1"
    if mac_dinh:
        try:
            with open(dau, encoding="utf-8") as f:
                cu = (f.read().split() + ["", "", "vbs"])[2] or "vbs"
        except OSError:
            cu = None
        if cu == che_do:
            if che_do == "ps1":
                try:
                    ghi_bo_mo_ps1()                       # bộ mở PowerShell luôn theo bản mo.py hiện tại
                except OSError:
                    pass
            return 0
    dich, args = _lenh_loi_tat_win(vbs_duoc)
    if thu_muc is None:
        ad = os.environ.get("APPDATA", "")
        thu_muc = [os.path.join(os.path.expanduser("~"), "Desktop"),
                   os.path.join(ad, "Microsoft", "Windows", "Start Menu", "Programs"),
                   os.path.join(ad, "Microsoft", "Internet Explorer", "Quick Launch", "User Pinned", "TaskBar")]
    # lối tắt "của Studio này": đối số chứa đường dẫn skill (mo.py / mo_studio.vbs) hoặc bộ mở PowerShell, hoặc trỏ thẳng pythonw của
    # skill; chỉ ghi lại khi khác đích mong muốn. So chuỗi không phân biệt hoa thường, KHÔNG dùng -like (đường có [ ] là ký tự đại diện).
    ps = ("$n=0; $sa=New-Object -ComObject Shell.Application; $ds=@($env:DS.Split('|')); $oc=[StringComparison]::OrdinalIgnoreCase; "
          "if($env:THEM_DESK -eq '1'){ try{ $ds += [Environment]::GetFolderPath('Desktop') }catch{} }; "
          "foreach($d in ($ds | Select-Object -Unique)){ if(-not (Test-Path -LiteralPath $d)){continue}; "
          "Get-ChildItem -LiteralPath $d -Filter '*.lnk' -Recurse -Depth 3 -ErrorAction SilentlyContinue | ForEach-Object { "
          "try{ $s=$sa.NameSpace($_.DirectoryName).ParseName($_.Name).GetLink }catch{ return }; if(-not $s){ return }; "
          "$a=[string]$s.Arguments; $t=[string]$s.Path; "
          "$cua=(($a.IndexOf($env:SKS, $oc) -ge 0) -and (($a.IndexOf('mo.py', $oc) -ge 0) -or ($a.IndexOf('mo_studio.vbs', $oc) -ge 0))) "
          "-or ($a.IndexOf($env:PS1, $oc) -ge 0) -or ($t.StartsWith($env:SKS, $oc) -and $t.EndsWith('pythonw.exe', $oc)); "
          "if($cua -and (($t -ne $env:WS) -or ($a -ne $env:ARGS))){ "
          "try{ $s.Path=$env:WS; $s.Arguments=$env:ARGS; $s.WorkingDirectory=$env:WD; $s.SetIconLocation($env:ICO,0); "
          "$s.Save(); $n++ }catch{} } } }; $n")
    env = dict(os.environ, DS="|".join(thu_muc), SKS=os.path.join(skill, ""), WS=dich, ARGS=args, PS1=P_BO_MO_PS1, WD=HERE,
               ICO=os.path.join(HERE, "web", "studio.ico"), THEM_DESK="1" if mac_dinh else "0")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], env=env, capture_output=True, timeout=60,
                           creationflags=0x08000000)
        n = int((r.stdout.decode("utf-8", "replace").strip().splitlines() or ["0"])[-1])
    except Exception as e:
        _nhat_ky(f"không đổi được lối tắt sang bộ mở {che_do}: {type(e).__name__}: {e}")
        return 0
    if mac_dinh:
        try:
            os.makedirs(DATA, exist_ok=True)
            with open(dau, "w", encoding="utf-8") as f:
                f.write(f"ok {n} {che_do}")
        except OSError:
            pass
    if n:
        _nhat_ky(f"đã đổi {n} lối tắt sang bộ mở {che_do}")
    return n


def _bao_tin_sau_mo():
    """câu báo gom lúc mở (C-18: đã tự khôi phục / chưa khôi phục được lần cập nhật dở) — hiện SAU khi Studio đã mở để không
    chặn cửa sổ; luôn có trong nhật ký + stderr."""
    while TIN_SAU_MO:
        chu, thong_tin = TIN_SAU_MO.pop(0)
        try:
            print(chu, file=sys.stderr, flush=True)
        except Exception:
            pass
        hop_thoai(chu, thong_tin=thong_tin)


def _chinh(a):
    if "--tat" in a:
        con = tat()
        if con:                                                    # bộ cài dựa vào mã thoát: ≠ 0 = chưa tắt được, chưa được chép đè
            chu = (f"Studio vẫn đang chạy ở cổng {', '.join(map(str, con))} sau 20 giây chờ tắt. Đóng Studio (hoặc khởi động "
                   f"lại máy) rồi làm lại. Nhật ký: {os.path.join(DATA, 'server.log')}")
            _nhat_ky(chu)
            print(chu, file=sys.stderr, flush=True)
            raise SystemExit(1)
        print("đã tắt Studio")
    elif "--loi-tat" in a:
        print("Đã tạo lối tắt:", loi_tat())
    else:
        bat()
        if "--chi-bat" not in a:
            cua_so()
        print(f"Studio: {URL}")
        _bao_tin_sau_mo()


if __name__ == "__main__":
    try:
        _chinh(sys.argv[1:])
    except SystemExit:
        raise
    except Exception as e:                                         # 1.2.23 (T1-15): dưới pythonw lỗi lạ cũng phải hiện, không chết im
        bao_loi(f"Studio gặp lỗi khi mở: {type(e).__name__}: {e}\n\n{LOI_CAI_LAI} Nhật ký: {os.path.join(DATA, 'mo-studio.log')}")
