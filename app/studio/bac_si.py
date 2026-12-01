#!/usr/bin/env python3
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""BÁC SĨ MÁY — kiểm mọi thứ skill cần, tự cài / tự sửa được gì thì sửa luôn. Người dùng không cần biết code.

    python studio/bac_si.py            # kiểm, in bảng
    python studio/bac_si.py --sua      # kiểm rồi tự sửa mọi mục sửa được (cài ffmpeg, uv, thư viện, kho…)
    python studio/bac_si.py --json     # kết quả dạng JSON (Studio đọc)

Không bao giờ: nhập mật khẩu / mã bản quyền hộ, đụng file bản quyền, tắt bảo mật hệ điều hành.
Việc cần người dùng tự làm (đăng nhập Claude, nhập mã) thì in hướng dẫn một dòng.
"""
import glob, json, os, platform, shutil, subprocess, sys, tempfile, time
from moi_truong import python_da_chon

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCRIPTS = os.path.join(SKILL, "scripts")
WIN = platform.system() == "Windows"
MAC = platform.system() == "Darwin"
MAC_ARM = MAC and platform.machine() == "arm64"
LINUX = platform.system() == "Linux"
WIN_ARM = WIN and platform.machine().upper() in ("ARM64", "AARCH64")          # 1.2.19 (E5)


def tep_yeu_cau():
    """1.2.19 (E1/E4): yêu cầu theo hệ — Windows: win · Mac Apple Silicon: mac · Mac Intel / Linux: linux (không có DirectML)"""
    if MAC_ARM:
        return os.path.join(SKILL, "yeu-cau-mac.txt")
    if WIN:
        return os.path.join(SKILL, "yeu-cau-win.txt")
    p = os.path.join(SKILL, "yeu-cau-linux.txt")
    return p if os.path.isfile(p) else os.path.join(SKILL, "yeu-cau-win.txt")
VENV_PY = python_da_chon() or (os.path.join(SKILL, ".venv", "Scripts", "python.exe") if WIN else os.path.join(SKILL, ".venv", "bin", "python"))
KHONG_CUA_SO = 0x08000000 if WIN else 0
# 1.2.23 (C-11): bỏ mediapipe — chỉ đường tách người 1.x đã chết (nen_tang.tach_nguoi) dùng; yeu-cau-win.txt không còn cài nó,
# đòi ở đây thì máy Windows cài mới báo đỏ "thiếu mediapipe" và "Tự sửa tất cả" không bao giờ xanh. Lõi tách người = MODNet (onnxruntime).
GOI = ["faster_whisper", "av",
       "numpy", "PIL", "scipy", "fontTools", "requests", "cryptography", "skia", "onnxruntime"]      # 1.2.19: lõi 1.3 cần faster-whisper trên MỌI hệ


def _localappdata():
    return os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")


def cong_cu_rieng():
    """1.2.23 (B-18): nơi Studio tự đặt công cụ tải trực tiếp khi máy Windows không có winget (không cần quyền quản trị)"""
    return os.path.join(_localappdata(), "StudioDungVideo", "cong-cu")


def ffmpeg_rieng():
    return os.path.join(cong_cu_rieng(), "ffmpeg", "bin")


def git_rieng():
    """PortableGit giải nén vào %LOCALAPPDATA%\\Programs\\Git — tim_git_bash() đã tìm ở đây"""
    return os.path.join(_localappdata(), "Programs", "Git")


def them_path():
    """winget / brew cài xong thì PATH của tiến trình đang chạy chưa có — tự thêm các chỗ quen thuộc."""
    ds = []
    if WIN:
        la = _localappdata()
        ds += [os.path.join(la, "Microsoft", "WinGet", "Links"), os.path.expanduser(r"~\.local\bin")]
        ds += glob.glob(os.path.join(la, "Microsoft", "WinGet", "Packages", "astral-sh.uv*"))
        ds += glob.glob(os.path.join(la, "Microsoft", "WinGet", "Packages", "Gyan.FFmpeg*", "*", "bin"))
        ds += [ffmpeg_rieng(), os.path.join(git_rieng(), "cmd")]          # 1.2.23 (B-18): bản tải trực tiếp khi không có winget
        ds += [os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Git", "cmd"),
               os.path.join(os.environ.get("APPDATA", ""), "npm")]
    else:
        ds += ["/opt/homebrew/bin", "/usr/local/bin", os.path.expanduser("~/.local/bin")]
    cu = os.environ.get("PATH", "")
    moi = [d for d in ds if os.path.isdir(d) and d not in cu]
    if moi:
        os.environ["PATH"] = os.pathsep.join(moi + [cu])


# 1.2.23 (B-18): NGÂN SÁCH THỜI GIAN NỘI BỘ của từng mục sửa (giây), tính từ dòng «→ Đang sửa:» — luôn nhỏ hơn trần của
# server.BS_TRAN_MUC (ffmpeg 1500 · uv 900 · git 1500 · utf8 300) một khoảng ≥ 150 s (một lần đọc mạng chờ tối đa 60 s + kiểm lại).
# Hết ngân sách thì bác sĩ TỰ dừng mục đó, in câu «Tải tay…» rồi đi tiếp mục sau — không để server giết cả cây vì «tiến trình cài đứng».
# Mục không có trong bảng: mỗi lệnh dùng trần riêng của nó như trước.
TRAN_MUC = {"utf8": 120, "ffmpeg": 1350, "uv": 750, "git": 1350,
            "ocr": 1300}                                     # T4-02: < trần mặc định server (BS_TRAN_MUC_MAC 1500) − 150 s
WINGET_TOI_DA = {"ffmpeg": 600, "uv": 300, "git": 600}       # winget treo (nguồn Store chập chờn) không được ăn hết ngân sách
_HET = {"luc": None, "ma": ""}                               # hạn chót của mục đang sửa — sua() đặt, sửa xong gỡ


def con_lai(toi_da):
    """số giây còn được dùng = min(toi_da, hạn chót mục đang sửa − bây giờ); không trong lượt sửa có hạn → toi_da"""
    if _HET["luc"] is None:
        return toi_da
    return min(toi_da, _HET["luc"] - time.time())


def _het_gio_chu():
    return f"hết thời gian dành cho mục «{_HET['ma']}» ({TRAN_MUC.get(_HET['ma'], '?')} s)"


def _con_chau(pid):
    """macOS: mọi pid con/cháu của `pid` (duyệt bảng `ps -A -o pid=,ppid=`), cháu trước cha. Không đọc được → []"""
    try:
        r = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, timeout=15)
        cha = {}
        for dong in r.stdout.decode("ascii", "replace").splitlines():
            ab = dong.split()
            if len(ab) == 2 and ab[0].isdigit() and ab[1].isdigit():
                cha.setdefault(int(ab[1]), []).append(int(ab[0]))
    except Exception:
        return []
    ra, hang, da = [], [int(pid)], {int(pid)}
    while hang:
        for c in cha.get(hang.pop(), []):
            if c not in da:
                da.add(c)
                ra.append(c)
                hang.append(c)
    return ra[::-1]


def _giet_cay(p):
    """giết tiến trình KÈM mọi tiến trình con/cháu (winget → bộ cài, powershell → uv, SFX…): taskkill /T (Windows) /
    duyệt cây ps (macOS).
    1.2.23 (B-18 vòng 3): macOS KHÔNG còn tách nhóm tiến trình riêng (start_new_session) cho lệnh con — lệnh con ở CÙNG nhóm với
    bác sĩ, nên server giết bác sĩ bằng killpg (Huỷ / quá trần) cũng giết luôn brew / uv pip / cai_dat.py… (không còn tiến trình
    cài mồ côi chạy chồng lên lượt sửa sau). Quá giờ ở đây thì giết theo cây (con cháu trước) chứ không theo nhóm — killpg nhóm
    chung sẽ giết luôn chính bác sĩ."""
    try:
        if WIN:
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, timeout=30, creationflags=KHONG_CUA_SO)
        else:
            import signal
            try:
                os.kill(p.pid, signal.SIGSTOP)                 # đóng băng gốc: không sinh thêm con trong lúc duyệt cây
            except OSError:
                pass
            for _ in range(2):                                 # hai lượt: con vừa sinh giữa lúc chụp bảng ps
                for c in _con_chau(p.pid):
                    try:
                        os.kill(c, signal.SIGKILL)
                    except OSError:
                        pass
    except Exception as e:                                   # taskkill bị chặn / cây đã tan → vẫn giết tiến trình chính
        ghi(f"   (không giết được cả cây tiến trình {p.pid}: {type(e).__name__}: {e})")
    try:
        p.kill()
    except OSError:
        pass


def _doc_tep_ra(f):
    if f is None:
        return ""
    try:
        f.seek(0)
        return f.read().decode("utf-8", "replace")
    except (OSError, ValueError):
        return ""


def chay(lenh, toi_da=900, **kw):
    """→ (mã, đầu ra stdout+stderr). 124 = quá thời gian, 127 = không có lệnh.
    1.2.23 (B-18): đầu ra ghi vào TỆP TẠM, không qua ống — subprocess.run(capture_output, timeout) trên Windows gọi communicate() sau
    kill() và chờ ống đóng: cháu (bộ cài winget sinh ra) còn giữ ống thì treo vô hạn. Quá giờ → giết CẢ CÂY. Trần mỗi lệnh bị cắt theo
    ngân sách của mục đang sửa (con_lai)."""
    toi_da = con_lai(toi_da)
    if _HET["luc"] is not None and toi_da < 5:
        return 124, f"quá thời gian — {_het_gio_chu()}, chưa chạy {os.path.basename(str(lenh[0]))}"
    env = kw.pop("env", None) or dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    try:
        f_ra, f_loi = tempfile.TemporaryFile(prefix="bac-si-"), tempfile.TemporaryFile(prefix="bac-si-")
        thieu = ""
    except OSError as e:                                     # ổ tạm đầy / bị khoá → vẫn chạy, chỉ không giữ đầu ra
        f_ra = f_loi = None
        thieu = f"\n(không ghi được đầu ra vào thư mục tạm: {e})"
    them = {"creationflags": KHONG_CUA_SO} if WIN else {}       # B-18 vòng 3: macOS cùng nhóm với bác sĩ (killpg của server với tới)
    try:
        p = subprocess.Popen(lenh, stdin=subprocess.DEVNULL, stdout=f_ra or subprocess.DEVNULL, stderr=f_loi or subprocess.DEVNULL,
                             env=env, **them, **kw)
    except FileNotFoundError as e:
        return 127, str(e)
    except OSError as e:
        return 126, f"không chạy được {lenh[0]}: {type(e).__name__}: {e}"
    try:
        try:
            rc = p.wait(timeout=max(1, toi_da))
        except subprocess.TimeoutExpired:
            _giet_cay(p)
            try:
                p.wait(timeout=30)
            except subprocess.TimeoutExpired:
                pass
            ra = (_doc_tep_ra(f_ra) + _doc_tep_ra(f_loi)).strip()
            ly = _het_gio_chu() if _HET["luc"] is not None and _HET["luc"] - time.time() < 5 else f"quá {int(toi_da)} s"
            return 124, (f"quá thời gian ({ly}) — đã dừng {os.path.basename(str(lenh[0]))} và các tiến trình con"
                         + ("\n" + "\n".join(ra.splitlines()[-6:]) if ra else "") + thieu)
        return rc, _doc_tep_ra(f_ra) + _doc_tep_ra(f_loi) + thieu
    finally:
        for f in (f_ra, f_loi):
            if f is not None:
                try:
                    f.close()
                except OSError:
                    pass


def py_skill(*args, toi_da=900):
    return chay([VENV_PY, *args], toi_da=toi_da, cwd=SKILL)


def ghi(chu):
    print(chu, flush=True)


# ------------------------------------------------------------------ từng mục kiểm
def k_utf8():
    if not WIN:
        return True, "không cần trên máy này"
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment")
        v = winreg.QueryValueEx(k, "PYTHONUTF8")[0]
        return str(v) == "1", "đã bật" if str(v) == "1" else f"đang là {v}"
    except OSError:
        return False, "chưa bật — script đọc chữ có dấu từ lệnh con sẽ lỗi bảng mã cp1252"


def s_utf8():
    return chay(["setx", "PYTHONUTF8", "1"])


def k_ffmpeg():
    a, b = shutil.which("ffmpeg"), shutil.which("ffprobe")
    return bool(a and b), a or "chưa có ffmpeg"


def _linux_goi(goi):
    """1.2.21: Linux không có brew — không tự cài, in lệnh theo bản phân phối để khách chạy"""
    return 1, (f"Linux: cài {goi} bằng trình quản lý gói của hệ, ví dụ  sudo apt install {goi}   (Debian/Ubuntu)  ·  "
               f"sudo dnf install {goi}   (Fedora)  ·  sudo pacman -S {goi}   (Arch) — rồi bấm 'Tự sửa tất cả' lại")


# ------------------------------------------------------------------ 1.2.23 (B-18): tải trực tiếp khi không có winget
def _winget(goi_id, toi_da=900):
    """→ (mã, chữ). Không có winget → (127, lý do) để bên gọi chuyển sang đường tải trực tiếp.
    1.2.23 (B-18): toi_da riêng (winget treo vì nguồn Store không được ăn hết ngân sách của mục — còn đường tải trực tiếp)."""
    if not shutil.which("winget"):
        return 127, "máy không có winget (Windows LTSC / bản cũ chưa có App Installer / máy công ty chặn Store)"
    return chay(["winget", "install", "--id", goi_id, "-e", "--silent",
                 "--accept-source-agreements", "--accept-package-agreements"], toi_da=toi_da)


def _mo_url(url, toi_da=60):
    """urllib dùng proxy hệ thống (biến HTTP(S)_PROXY, trên Windows đọc cả cài đặt proxy của Internet Options).
    1.2.23 (B-18): chờ kết nối/đọc không quá phần còn lại của ngân sách mục đang sửa."""
    import urllib.request
    toi_da = con_lai(toi_da)
    if toi_da < 3:
        raise TimeoutError(_het_gio_chu())
    rq = urllib.request.Request(url, headers={"User-Agent": "studio-bac-si/1.2.23"})
    return urllib.request.build_opener(urllib.request.ProxyHandler()).open(rq, timeout=toi_da)


def _doc_url(url, toi_da=60, toi_da_byte=2_000_000):
    with _mo_url(url, toi_da) as r:
        return r.read(toi_da_byte).decode("utf-8", "replace")


def _tai(url, dich, can_byte=0, han_giay=1800, du_tru=0):
    """tải url → dich (qua tệp .dang-tai rồi đổi tên). → (True, sha256 hex) hoặc (False, lý do tiếng Việt).
    Kiểm chỗ trống trước; mỗi lần đọc chờ tối đa 60 s (mạng treo không chờ vô hạn); tổng thời gian tối đa han_giay.
    1.2.23 (B-18): han_giay còn bị cắt theo ngân sách mục đang sửa, chừa du_tru giây cho bước sau (giải nén, chạy thử);
    đọc từng khúc ≤ 64 KB (read1: một lần nhận) để mạng rất chậm cũng không vượt hạn quá một lần chờ."""
    import hashlib
    han_giay = con_lai(han_giay) - du_tru
    if han_giay < 10:
        return False, f"không tải được {url}: {_het_gio_chu() if _HET['luc'] is not None else 'không còn thời gian'}"
    thu = os.path.dirname(dich)
    try:
        os.makedirs(thu, exist_ok=True)
        trong = shutil.disk_usage(thu).free
    except OSError as e:
        return False, f"không tạo được thư mục {thu}: {e}"
    if can_byte and trong < can_byte:
        return False, f"ổ chứa {thu} chỉ còn {trong / 1e6:.0f} MB, cần khoảng {can_byte / 1e6:.0f} MB — dọn bớt rồi bấm sửa lại"
    tam = dich + ".dang-tai"
    h, da, moc, bat_dau = hashlib.sha256(), 0, 0, time.time()
    try:
        with _mo_url(url, toi_da=min(60, han_giay)) as r, open(tam, "wb") as o:
            tong = int(r.headers.get("Content-Length") or 0)
            if tong and trong < tong + 50_000_000:
                raise OSError(f"ổ chỉ còn {trong / 1e6:.0f} MB, tệp cần {tong / 1e6:.0f} MB")
            doc = getattr(r, "read1", None) or r.read
            while True:
                if time.time() - bat_dau > han_giay:
                    raise TimeoutError(f"tải quá {max(1, int(han_giay) // 60)} phút (đã được {da / 1e6:.0f}"
                                       + (f"/{tong / 1e6:.0f}" if tong else "") + " MB) — mạng quá chậm")
                k = doc(1 << 16)
                if not k:
                    break
                o.write(k); h.update(k); da += len(k)
                if tong and da * 10 // tong > moc:
                    moc = da * 10 // tong
                    ghi(f"   … đã tải {da / 1e6:.0f}/{tong / 1e6:.0f} MB")
            if tong and da < tong:
                raise OSError(f"kết nối đứt giữa chừng ({da / 1e6:.0f}/{tong / 1e6:.0f} MB)")
        os.replace(tam, dich)
        return True, h.hexdigest()
    except Exception as e:                                  # mạng chặn / proxy / hết chỗ / quá giờ → báo rõ, không treo
        try:
            os.remove(tam)
        except OSError:
            pass
        return False, f"không tải được {url}: {type(e).__name__}: {e}"


def _sha_tu(url, ten):
    """đọc tệp tổng kiểm sha256 (một mã, hoặc dạng 'mã  tên-tệp' nhiều dòng) → mã của `ten`, None nếu không đọc được"""
    import re
    try:
        chu = _doc_url(url, toi_da=30)
    except Exception:
        return None
    for dong in chu.splitlines():
        m = re.search(r"\b([0-9a-fA-F]{64})\b", dong)
        if m and (ten in dong or len(chu.split()) <= 2):
            return m.group(1).lower()
    return None


NGUON_FFMPEG_WIN = [      # (zip, tệp tổng kiểm sha256) — bản dựng sẵn chính thức được trang ffmpeg.org dẫn tới
    ("https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip",
     "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip.sha256"),
    ("https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip",
     "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/checksums.sha256"),
]


def _ffmpeg_zip(nguon=None):
    """tải bản zip ffmpeg dựng sẵn → giải ffmpeg.exe + ffprobe.exe vào ffmpeg_rieng() (them_path() đã có thư mục này)"""
    import zipfile
    dich_bin = ffmpeg_rieng()
    zip_tam = os.path.join(cong_cu_rieng(), "ffmpeg-tai.zip")
    loi = []
    for url, url_sha in (nguon or NGUON_FFMPEG_WIN):
        ghi(f"   tải ffmpeg từ {url.split('/')[2]} …")
        mong = _sha_tu(url_sha, os.path.basename(url)) if url_sha else None     # đọc tổng kiểm TRƯỚC (tệp nhỏ) — không hết giờ giữa chừng
        ok, kq = _tai(url, zip_tam, can_byte=400_000_000, du_tru=90)            # chừa 90 s cho giải nén + chạy thử
        if not ok:
            loi.append(kq); continue
        if mong and mong != kq:
            loi.append(f"{url}: tổng kiểm sha256 không khớp (tệp tải về bị hỏng hoặc bị thay) — bỏ")
            os.remove(zip_tam); continue
        try:
            os.makedirs(dich_bin, exist_ok=True)
            with zipfile.ZipFile(zip_tam) as z:
                can = {"ffmpeg.exe": None, "ffprobe.exe": None}
                for ten in z.namelist():
                    b = ten.replace("\\", "/").rsplit("/", 1)[-1].lower()
                    if b in can and "/bin/" in "/" + ten.replace("\\", "/").lower():
                        can[b] = ten
                thieu = [k for k, v in can.items() if not v]
                if thieu:
                    raise ValueError("trong zip không có " + ", ".join(thieu))
                for b, ten in can.items():
                    tam = os.path.join(dich_bin, b + ".moi")
                    with z.open(ten) as i, open(tam, "wb") as o:
                        shutil.copyfileobj(i, o, 1 << 20)
                    os.replace(tam, os.path.join(dich_bin, b))
        except Exception as e:
            loi.append(f"{url}: giải nén lỗi {type(e).__name__}: {e}"); continue
        finally:
            try:
                os.remove(zip_tam)
            except OSError:
                pass
        rc, out = chay([os.path.join(dich_bin, "ffmpeg.exe"), "-hide_banner", "-version"], toi_da=60)
        if rc == 0:
            them_path()
            return 0, f"đã đặt ffmpeg vào {dich_bin} ({(out.splitlines() or ['?'])[0][:80]})"
        loi.append(f"{url}: ffmpeg tải về không chạy được (mã {rc}): {out.strip()[-160:]}")
    return 1, ("Không tự tải được ffmpeg: " + " | ".join(loi) + f"\nTải tay: mở {NGUON_FFMPEG_WIN[0][0]} , giải nén, "
               f"chép ffmpeg.exe và ffprobe.exe (trong thư mục bin) vào {dich_bin} rồi bấm 'Tự sửa tất cả' lại.")


def s_ffmpeg():
    if WIN:
        rc, out = _winget("Gyan.FFmpeg", toi_da=WINGET_TOI_DA["ffmpeg"])
        them_path()
        if rc == 0 and k_ffmpeg()[0]:
            return rc, out
        ghi(f"   winget không cài được ffmpeg ({out.strip().splitlines()[-1][:120] if out.strip() else rc}) — tải bản dựng sẵn…")
        rc2, out2 = _ffmpeg_zip()
        return rc2, (out.strip() + "\n" + out2).strip()
    if MAC:
        return chay(["brew", "install", "ffmpeg"])
    return _linux_goi("ffmpeg")


def k_uv():
    return bool(shutil.which("uv")), shutil.which("uv") or "chưa có uv (trình cài Python)"


def s_uv():
    if WIN:
        rc, out = _winget("astral-sh.uv", toi_da=WINGET_TOI_DA["uv"])
        them_path()
        if rc == 0 and k_uv()[0]:
            return rc, out
        # 1.2.23 (B-18): không có winget / winget lỗi → bộ cài chính thức của uv (đặt vào ~\.local\bin, không cần quyền quản trị)
        ghi("   winget không cài được uv — dùng bộ cài chính thức astral.sh…")
        rc2, out2 = chay(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                          "irm https://astral.sh/uv/install.ps1 | iex"], toi_da=600)
        them_path()
        if rc2 == 0 and k_uv()[0]:
            return 0, out2
        return 1, (out.strip() + "\n" + out2.strip() + "\nKhông tự cài được uv (mạng chặn?). Tải tay: "
                   "https://github.com/astral-sh/uv/releases/latest — tệp uv-x86_64-pc-windows-msvc.zip, giải nén uv.exe vào "
                   + os.path.expanduser(r"~\.local\bin") + " rồi bấm 'Tự sửa tất cả' lại.").strip()
    if MAC:
        return chay(["brew", "install", "uv"])
    r = chay(["sh", "-c", "curl -LsSf https://astral.sh/uv/install.sh | sh"], toi_da=600)     # Linux: bộ cài chính thức của uv
    return r if r[0] == 0 else _linux_goi("uv")


def k_venv():
    if not os.path.isfile(VENV_PY):
        return False, "chưa tạo môi trường Python của skill"
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import sua_venv                                  # 1.2.12: .venv còn file nhưng mất "gốc" Python (uv nâng/gỡ 3.12.x)
    if not sua_venv.goc_ok():
        return False, f"môi trường Python mất gốc ({sua_venv.goc()}) — app ngoài Desktop báo 'No Python at…'"
    return True, VENV_PY


def s_venv():
    if python_da_chon():
        ok, detail = k_venv()
        return (0 if ok else 1), detail + " — môi trường do start.bat quản lý, không tự đổi Python."
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import sua_venv
    if os.path.isfile(VENV_PY) and os.path.isfile(sua_venv.CFG):
        try:
            ok, mt = sua_venv.chua()
        except Exception as e:                      # 1.2.23 (B-22): uv python install quá 900 s / pyvenv.cfg bị khoá → báo, lùi về bộ cài
            ok, mt = False, f"chữa gốc môi trường Python không được ({_loi_chu(e)}) — chạy bộ cài chính thức"
        ghi("  " + mt)
        if ok:
            return 0, mt                            # 1.2.22: trả (mã, chữ) như mọi hàm sửa — trước trả 0 → "Tự sửa tất cả" nổ TypeError
    return s_cai_dat()


def s_cai_dat():
    """bộ cài chính thức của skill: venv, gói, model, kho, font tĩnh, bản đồ kho"""
    return chay([sys.executable, os.path.join(SCRIPTS, "cai_dat.py")], toi_da=3600, cwd=SKILL)


def k_goi():
    if not os.path.isfile(VENV_PY):
        return False, "chưa có môi trường Python"
    ma = ";".join(f"__import__('{g}')" for g in GOI)
    rc, out = py_skill("-c", ma + ";print('ok')", toi_da=120)
    if rc:
        return False, "thiếu thư viện: " + out.strip().splitlines()[-1][:160]
    if True:
        rc, v = py_skill("-c", "import av;print(av.__version__)", toi_da=60)
        try:
            if int(v.strip().split(".")[0]) >= 15:
                return False, f"av {v.strip()} không hợp với faster-whisper 1.2.1 (cần 14.2.0)"
        except ValueError:
            pass
    return True, "đủ " + ", ".join(GOI)


def s_goi():
    uv = shutil.which("uv")
    yc = tep_yeu_cau()
    if not uv:
        return 1, "chưa có uv"
    rc, out = chay([uv, "pip", "install", "--python", VENV_PY, "-r", yc], toi_da=1800)
    if rc == 0 and WIN:
        # 1.3: faster-whisper/rapidocr kéo bản onnxruntime CPU → cài lại bản DirectML (cùng mô-đun, thêm chạy trên card) cho tách người
        rc2, out2 = chay([uv, "pip", "install", "--python", VENV_PY, "--reinstall", "--no-deps", "onnxruntime-directml"], toi_da=900)
        out += out2
    return rc, out


# 1.2.23 (B-21): đường dẫn đi qua sys.argv, không chèn vào mã nhúng (tên người dùng O'Neil, thư mục có dấu nháy không làm vỡ cú pháp)
_THU_GIAI_MA = "import sys;from faster_whisper.audio import decode_audio;a=decode_audio(sys.argv[1]);print(len(a))"


def k_nhan_giong():
    """thử giải mã 1 giây âm thanh đúng như máy dựng làm — bắt lỗi kiểu av/faster-whisper.
    1.2.23 (B-21): MỌI hệ (cả Mac Apple Silicon) thử faster_whisper.audio.decode_audio — lõi 1.3 (v3/doc/loi.py) nhận giọng bằng
    faster-whisper; bản cũ trên Mac M chỉ import mlx_whisper nên báo xanh khi đường giải mã thật hỏng."""
    if not os.path.isfile(VENV_PY) or not shutil.which("ffmpeg"):
        return False, "chưa đủ điều kiện để thử"
    try:
        fd, wav = tempfile.mkstemp(prefix="bac-si-thu-", suffix=".wav")       # tên riêng mỗi lần: hai lần kiểm cùng lúc không giẫm nhau
        os.close(fd)
    except OSError as e:
        return False, f"không tạo được tệp tạm để thử ({e}) — ổ tạm đầy hoặc bị khoá?"
    try:
        rc0, out0 = chay(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-ar", "16000", "-ac", "1", wav], toi_da=60)
        if rc0 != 0:
            return False, "ffmpeg không tạo được âm thanh thử: " + ((out0.strip().splitlines() or [f"mã {rc0}"])[-1])[:160]
        rc, out = py_skill("-c", _THU_GIAI_MA, wav, toi_da=120)
    finally:
        try:
            os.remove(wav)
        except OSError:
            pass
    dong = (out.strip().splitlines() or ["(không in gì)"])[-1]
    if rc == 0 and dong.isdigit() and int(dong) > 0:
        return True, "giải mã âm thanh được (faster-whisper)"
    return False, dong[:200]


# 1.2.23 (T4-02 đợt 2): mục «OCR học mẫu». Học mẫu (v3/hoc/dong_hoc, ban_ghi) dừng với OcrKhongChay và bảo khách "mở Bác sĩ Studio
# để cài lại gói OCR" — trước đây Bác sĩ không có mục nào kiểm OCR (GOI không có rapidocr_onnxruntime) và s_goi cài -r yeu-cau KHÔNG
# --reinstall nên gói đã cài mà hỏng DLL / .onnx bị diệt virus cách ly không bao giờ được cài lại. Thử ĐÚNG như dong_hoc._ocr_may
# (RapidOCR(det_limit_side_len=736, det_limit_type="max")) + đọc một ảnh trắng nhỏ — CPU (use_dml/use_cuda của rapidocr mặc định tắt).
_THU_OCR = ("import numpy as np\nfrom rapidocr_onnxruntime import RapidOCR\n"
            "m=RapidOCR(det_limit_side_len=736,det_limit_type='max',print_verbose=False)\n"
            "m(np.full((48,160,3),255,dtype=np.uint8))\nprint('OCR_OK',flush=True)")
OCR_THU_TOI_DA = 120
GOI_OCR = ("rapidocr_onnxruntime", "onnxruntime")


def k_ocr():
    if not os.path.isfile(VENV_PY):
        return False, "chưa có môi trường Python"
    rc, out = py_skill("-c", _THU_OCR, toi_da=OCR_THU_TOI_DA)
    if rc == 0 and "OCR_OK" in (out or ""):
        return True, "đọc chữ được (rapidocr_onnxruntime, CPU)"
    if rc == 124:
        return False, f"thử OCR quá {OCR_THU_TOI_DA} s không xong (máy quá bận hoặc phần mềm diệt virus đang quét tệp mô hình .onnx)"
    dong = [d.strip() for d in (out or "").strip().splitlines() if d.strip()]
    loi = dong[-1][:180] if dong else f"mã thoát {rc}"
    return False, f"OCR học mẫu không chạy được: {loi} — bấm Sửa để cài lại gói OCR"


def s_ocr():
    """cài LẠI gói OCR (--reinstall-package, không đụng gói khác; gói thiếu thì cài mới). Lần 1 dùng bộ đệm của uv (máy offline vẫn
    sửa được tệp bị xoá); kiểm lại vẫn hỏng → lần 2 --no-cache (tải mới — tệp trong bộ đệm cũng có thể đã bị cách ly)."""
    uv = shutil.which("uv")
    if not uv:
        return 1, "chưa có uv — sửa mục «uv» trước"
    if not os.path.isfile(VENV_PY):
        return 1, "chưa có môi trường Python — sửa mục «Môi trường Python của skill» trước"
    lenh = [uv, "pip", "install", "--python", VENV_PY]
    for g in GOI_OCR:
        lenh += ["--reinstall-package", g]
    out_all, rc = "", 1
    for them in ([], ["--no-cache"]):
        rc, out = chay(lenh + them + list(GOI_OCR), toi_da=600)
        out_all += out
        if rc == 0 and WIN:                                 # như s_goi: rapidocr kéo onnxruntime bản CPU → đặt lại bản DirectML (tách người)
            rc2, out2 = chay([uv, "pip", "install", "--python", VENV_PY, "--reinstall", "--no-deps", "onnxruntime-directml"] + them,
                             toi_da=600)
            out_all += out2
            rc = rc or rc2
        if rc == 0 and k_ocr()[0]:
            return 0, out_all
        if rc == 124 or (_HET["luc"] is not None and con_lai(600) < 60):
            break                                           # hết thời gian dành cho mục — không thử lần 2
    return (rc or 1), out_all


def k_kho():
    if not os.path.isfile(VENV_PY):
        return False, "chưa có môi trường Python"
    rc, out = py_skill(os.path.join(SCRIPTS, "kit.py"), toi_da=60)
    if "kho đủ dùng" in out:
        return True, (out.strip().splitlines() or ["?"])[0][:160]
    # 1.2.12: khách tự xoá kho sạch để lấy chỗ trống → Studio vẫn chạy đủ: font dự phòng đi kèm skill (v2/font-them)
    # + danh mục kho 2.0 (tài nguyên còn file thật, tra theo nghĩa). Chỉ báo lỗi khi cả hai cùng thiếu.
    ft = os.path.join(SKILL, "v2", "font-them")
    co_font = os.path.isdir(ft) and sum(f.lower().endswith((".ttf", ".otf")) for f in os.listdir(ft)) >= 3
    ok_dm, dm = k_kho_v3()
    if co_font and ok_dm:
        return True, f"kho sạch đã gỡ — dùng font đi kèm skill + chỉ mục kho ({dm})"
    return False, "kho thiếu: " + " ".join(out.split("THIẾU:")[-1].split())[:200]


def k_kho_v3():
    """1.3: chỉ mục kho của lõi mới (v3/kho) — tài nguyên có nghĩa tiếng Việt để gói kho cho từng video"""
    if not os.path.isfile(VENV_PY):
        return False, "chưa có môi trường Python"
    j = _kho_tt()
    if not j:
        return False, "không đọc được chỉ mục kho: " + _KHO_LOI[0][:160]
    n, co_nghia = int(j.get("n") or 0), int(j.get("ai") or 0)
    if n == 0:
        return False, "chưa lập chỉ mục kho"
    chu = f"{n} tài nguyên, {co_nghia} đã gắn nghĩa" + ("" if co_nghia else " (tìm theo tên tệp — gắn nghĩa tuỳ chọn)")
    if _kho_lap_do(j):
        # 1.2.23 (K-07): lần lập trước dừng giữa chừng (quá trần / tắt Studio / mất điện) — lap.py ghi theo lô nên phần đã đo còn nguyên,
        # Studio vẫn tra kho được. Báo ✗ để lượt mở Studio sau tự lập TIẾP ở nền (server: kho_v3 hỏng → lap_kho_nen, không chặn gửi
        # việc) hoặc người dùng bấm Sửa; lập tiếp chỉ đo phần còn lại.
        return False, (chu + " — lần lập chỉ mục trước dừng giữa chừng; đủ dùng, phần còn lại Studio lập tiếp ở nền khi mở "
                       "(hoặc bấm Sửa), không đo lại phần đã xong")
    return True, chu


# 1.2.23 (K-07): trạng thái chỉ mục kho đọc trong .venv (cần chung + kho.csdl của lõi). `lap` = lúc lap.py lập XONG lần gần nhất
# (chi-muc.json → "luc", lap.py chỉ ghi khi chạy trọn; gan_nghia ghi tệp này nhưng không có "luc" của nó), `dang` = dấu
# lap-do-dang.json bác sĩ đặt TRƯỚC khi chạy lap.py và gỡ khi lap.py thoát mã 0 (bị giết / quá trần thì dấu còn).
_DOC_KHO = ("import sys,os,json,time;sys.path.insert(0,'v3');import chung;d=chung.duong('kho_chi_muc')\n"
            "if os.path.isfile(os.path.join(d,'kho.sqlite')):\n"
            "    from kho import csdl;t=csdl.thong_ke(d);n,a=t['muc'],t['ai_nghia']\n"
            "else:\n"
            "    p=os.path.join(d,'danh-muc.jsonl');n=sum(1 for _ in open(p,encoding='utf-8')) if os.path.isfile(p) else 0\n"
            "    a=len(json.load(open(os.path.join(d,'ai-nghia.json'),encoding='utf-8')) if os.path.isfile(os.path.join(d,'ai-nghia.json')) else {})\n"
            "cm=chung.doc_json(os.path.join(d,'chi-muc.json'),{});cm=cm if isinstance(cm,dict) else {}\n"
            "try:\n"
            "    lap=time.mktime(time.strptime(str(cm.get('luc')),'%Y-%m-%d %H:%M:%S'))\n"
            "except Exception:\n"
            "    lap=None\n"
            "dd=chung.doc_json(os.path.join(d,'lap-do-dang.json'),{});dd=dd if isinstance(dd,dict) else {}\n"
            "print('KHO'+json.dumps({'d':d,'n':n,'ai':a,'lap':lap,'dang':dd.get('luc'),'sqlite':os.path.isfile(os.path.join(d,'kho.sqlite'))},ensure_ascii=False))")
TEP_LAP_DO = "lap-do-dang.json"
_KHO_LOI = ["?"]


def _kho_tt(toi_da=120):
    """→ {"d","n","ai","lap","dang","sqlite"} hoặc None (lỗi ghi vào _KHO_LOI[0])"""
    rc, out = py_skill("-c", _DOC_KHO, toi_da=toi_da)
    j = _json_dong(out, "KHO")
    if not j:
        _KHO_LOI[0] = (out.strip().splitlines() or [f"mã {rc}"])[-1]
    return j


def _kho_lap_do(j):
    """chỉ mục có mục nhưng lập chưa trọn: (a) SQLite có mục mà lap.py chưa từng chạy trọn (chi-muc.json không có "luc") — lần lập
    đầu bị giết; (b) dấu lap-do-dang.json mới hơn lần lập trọn gần nhất."""
    if not j or not int(j.get("n") or 0):
        return False
    lap, dang = j.get("lap"), j.get("dang")
    if j.get("sqlite") and lap is None:
        return True
    try:
        return dang is not None and (lap is None or float(dang) > float(lap) + 1)
    except (TypeError, ValueError):
        return False


LAP_KHO_TOI_DA = 3600          # < server.BS_TRAN_MUC["kho_v3"] (4100) − kiểm lại; lap.py ghi theo lô nên quá trần vẫn giữ phần đã đo
LAP_KHO_NHIP = 120             # giây giữa hai dòng tiến độ "… chỉ mục kho đã ghi N tài nguyên"


def _dat_dau_lap(d, bat):
    p = os.path.join(d, TEP_LAP_DO)
    try:
        if bat:
            os.makedirs(d, exist_ok=True)
            tam = f"{p}.{os.getpid()}.tmp"
            with open(tam, "w", encoding="utf-8") as f:
                json.dump({"luc": time.time(), "pid": os.getpid(), "boi": "bac_si"}, f)
            os.replace(tam, p)
        elif os.path.exists(p):
            os.remove(p)
    except OSError as e:
        ghi(f"   (không {'đặt' if bat else 'gỡ'} được dấu lập kho {p}: {e})")


def s_kho_v3():
    """lập chỉ mục kho (v3/kho/lap.py). 1.2.23 (K-07): lap.py ghi csdl theo lô → quá trần LAP_KHO_TOI_DA / bị giết vẫn giữ phần đã đo,
    lần sau chỉ đo phần còn lại. Bác sĩ in tiến độ (số tài nguyên đã ghi) mỗi LAP_KHO_NHIP giây — bản cũ im cả giờ — và đặt dấu
    lap-do-dang.json để k_kho_v3 biết lần lập dừng giữa chừng (Studio lập tiếp ở nền khi mở)."""
    import threading
    j0 = _kho_tt(toi_da=60)
    d = (j0 or {}).get("d")
    if d:
        _dat_dau_lap(d, True)
    xong = threading.Event()
    bat_dau = time.time()

    def nhip():
        while not xong.wait(LAP_KHO_NHIP):
            j = _kho_tt(toi_da=60)
            if xong.is_set():
                return
            ghi(f"   … đang lập chỉ mục kho: đã ghi {int((j or {}).get('n') or 0)} tài nguyên "
                f"({int((time.time() - bat_dau) // 60)} phút)" if j else f"   … đang lập chỉ mục kho ({int((time.time() - bat_dau) // 60)} phút)")
    t = threading.Thread(target=nhip, daemon=True)
    t.start()
    try:
        rc, out = py_skill(os.path.join(SKILL, "v3", "kho", "lap.py"), toi_da=LAP_KHO_TOI_DA)
    finally:
        xong.set()
    if rc == 0 and d:
        _dat_dau_lap(d, False)
    elif rc != 0:
        j = _kho_tt(toi_da=60)
        n = int((j or {}).get("n") or 0)
        if n:
            out = (str(out or "").rstrip() + f"\nLần lập này dừng ({'quá ' + str(LAP_KHO_TOI_DA // 60) + ' phút' if rc == 124 else 'mã ' + str(rc)})"
                   f" — đã giữ {n} tài nguyên đo xong; Studio lập tiếp phần còn lại ở nền lần mở sau (hoặc bấm Sửa lại).")
    return rc, out


# 1.2.23 (C-28): bản đồ kho (kho.json) lập bằng luật phân loại cũ — trên Windows nhạc nền kho sạch bị xếp thành SFX. Máy đã cài
# trước 1.2.23 giữ kho.json cũ qua cập nhật → bác sĩ phát hiện (phien.json thiếu / phiên thấp) và sửa bằng `ban_do_kho.py lap-neu-cu`
# (chỉ xếp loại lại từ đường dẫn, không ffprobe — vài giây). Chưa có kho.json thì không phải việc của mục này (bộ cài lập đầy đủ).
_DOC_BAN_DO = ("import sys,os,json;sys.path.insert(0,'scripts');import ban_do_kho as b;"
               "print('BDK'+json.dumps({'co':os.path.isfile(os.path.join(b.RA,'kho.json')),'phien':b.phien_hien_tai(),"
               "'can':b.PHIEN_PHAN_LOAI}))")


def k_ban_do_kho():
    if not os.path.isfile(VENV_PY):
        return None, "chưa có môi trường Python"
    rc, out = py_skill("-c", _DOC_BAN_DO, toi_da=60)
    j = _json_dong(out, "BDK")
    if not j:
        return None, "không đọc được bản đồ kho: " + ((out.strip().splitlines() or [f"mã {rc}"])[-1])[:160]
    if not j.get("co"):
        return None, "chưa có bản đồ kho (bộ cài / 'Kho tài nguyên sạch' lập khi cần)"
    if int(j.get("phien") or 0) < int(j.get("can") or 0):
        return False, (f"bản đồ kho lập bằng luật phân loại cũ (phiên {j.get('phien') or 0} < {j.get('can')}) — nhạc nền có thể bị "
                       "xếp nhầm thành SFX; bấm Sửa để xếp loại lại (vài giây, không quét lại kho)")
    return True, f"bản đồ kho theo luật phân loại phiên {j.get('phien')}"


def s_ban_do_kho():
    ok, ct = k_ban_do_kho()
    if ok is None:                                         # chưa có kho.json: lap-neu-cu sẽ quét cả kho (lâu) — không phải việc mục này
        return 1, ct
    return py_skill(os.path.join(SCRIPTS, "ban_do_kho.py"), "lap-neu-cu", toi_da=600)


def k_bo_qua():
    if not os.path.isfile(VENV_PY):
        return False, "chưa có môi trường Python"
    rc, out = py_skill("-c", "import sys;sys.path.insert(0,'scripts');import kit;print(kit.bo_mua() or '-')", toi_da=60)
    d = out.strip().splitlines()[-1] if out.strip() else "-"
    if d != "-":
        return True, d
    rc, out = py_skill(os.path.join(SCRIPTS, "kit.py"), "tim-bo-mua", toi_da=300)
    if "Đã thấy" in out:
        return False, "đã tải về nhưng chưa nối vào skill"
    return None, ("chưa có kho tài nguyên ~8 GB (tuỳ chọn) — tải từ Google Drive (nút «Tải kho tài nguyên» ở Hệ thống › Kho tài nguyên), "
                  "giải nén vào Tải xuống rồi bấm Sửa")


def s_bo_qua():
    rc, out = py_skill(os.path.join(SCRIPTS, "kit.py"), "tim-bo-mua", "--ghi", toi_da=300)
    if rc == 0 and "Đã thấy" in out:
        rc2, out2 = s_kho_v3()
        return rc2, out + out2
    return rc, out


# ------------------------------------------------------------------ 1.2.23 (C-29): yt-dlp trong .venv (tải video mẫu từ link)
# tai-video-kenh/scripts/taivideo.py gọi `python -m yt_dlp` của CHÍNH .venv: link YouTube chỉ có đường này, TikTok/Facebook dùng nó làm dự
# phòng. YouTube đổi thường xuyên → bản yt-dlp quá YTDLP_CU_NGAY ngày coi là cũ, «Tự sửa tất cả» nâng (chỉ nâng gói yt-dlp, không đụng
# thư viện khác của .venv).
YTDLP_CU_NGAY = 60
_DOC_YTDLP = ("import json\ntry:\n    import yt_dlp.version as v;print('YTDLP'+json.dumps({'ban':v.__version__}))\n"
              "except Exception as e:\n    print('YTDLP'+json.dumps({'ban':None,'loi':type(e).__name__+': '+str(e)[:160]}))")


def _tuoi_ytdlp(ban, bay=None):
    """'2025.10.22' / '2025.10.22.123456' → số ngày từ lúc phát hành (None nếu không đọc được)"""
    try:
        y, m, d = (int(x) for x in str(ban).split(".")[:3])
        return ((bay or time.time()) - time.mktime((y, m, d, 12, 0, 0, 0, 0, -1))) / 86400
    except (TypeError, ValueError, OverflowError):
        return None


def k_ytdlp():
    if not os.path.isfile(VENV_PY):
        return None, "chưa có môi trường Python"
    rc, out = py_skill("-c", _DOC_YTDLP, toi_da=60)
    j = _json_dong(out, "YTDLP")
    if j is None:
        return None, "không kiểm được yt-dlp: " + ((out.strip().splitlines() or [f"mã {rc}"])[-1])[:160]
    if not j.get("ban"):
        return False, ("chưa có yt-dlp — dán link YouTube vào Studio sẽ không tải được (TikTok/Facebook mất đường dự phòng); "
                       "bấm Sửa để cài (cần mạng)")
    tuoi = _tuoi_ytdlp(j["ban"])
    if tuoi is not None and tuoi > YTDLP_CU_NGAY:
        return False, (f"yt-dlp {j['ban']} đã cũ ({tuoi:.0f} ngày) — YouTube đổi thường xuyên, bản cũ hay tải hỏng; "
                       "bấm Sửa để cập nhật (cần mạng)")
    return True, f"yt-dlp {j['ban']}"


_DOC_LAM_DEP = ("import json\ntry:\n import mediapipe as mp, numpy as np\n mp.solutions.face_mesh.FaceMesh(static_image_mode=True).close()\n"
                " print('LAMDEP ' + json.dumps({'ok': True, 'ban': getattr(mp, '__version__', '?'), 'numpy': np.__version__}))\n"
                "except Exception as e:\n print('LAMDEP ' + json.dumps({'ok': False, 'loi': type(e).__name__ + ': ' + str(e)[:160]}))\n")
GOI_LAM_DEP = ["mediapipe==0.10.21", "absl-py", "flatbuffers", "protobuf>=4.25,<5", "attrs", "sounddevice", "sentencepiece"]


def k_lam_dep():
    """1.4.2: bộ điểm mặt cho làm đẹp (mịn da theo mặt nạ, môi hồng, thon mặt) — TUỲ CHỌN"""
    if not os.path.isfile(VENV_PY):
        return None, "chưa có môi trường Python"
    rc, out = py_skill("-c", _DOC_LAM_DEP, toi_da=90)
    j = _json_dong(out, "LAMDEP")
    if j and j.get("ok"):
        return True, f"bộ điểm mặt mediapipe {j.get('ban')} (numpy {j.get('numpy')})"
    return False, ("chưa có bộ làm đẹp theo mặt (môi hồng, thon mặt, mịn da đúng vùng da) — chỉ cần khi dùng làm đẹp; bấm Sửa để cài "
                   "(~40 MB, cần mạng)" + (f" · {j.get('loi')}" if j and j.get("loi") else ""))


def s_lam_dep():
    """cài mediapipe KHÔNG kéo phụ thuộc (--no-deps: giữ numpy 2 của Studio), rồi đúng các gói nhẹ FaceMesh cần"""
    uv = shutil.which("uv")
    if not uv:
        return 1, "chưa có uv (mục «uv» phải sửa trước)"
    if not os.path.isfile(VENV_PY):
        return 1, "chưa có môi trường Python"
    rc, out = chay([uv, "pip", "install", "--python", VENV_PY, "--no-deps"] + GOI_LAM_DEP, toi_da=900)
    if rc != 0:
        return rc, out
    rc2, out2 = py_skill("-c", _DOC_LAM_DEP, toi_da=90)
    j = _json_dong(out2, "LAMDEP")
    return (0, out) if j and j.get("ok") else (1, (out or "") + "\n" + (out2 or ""))


def s_ytdlp():
    uv = shutil.which("uv")
    if not uv:
        return 1, "chưa có uv (mục «uv» phải sửa trước)"
    if not os.path.isfile(VENV_PY):
        return 1, "chưa có môi trường Python"
    return chay([uv, "pip", "install", "--python", VENV_PY, "--upgrade-package", "yt-dlp", "yt-dlp"], toi_da=600)


# ------------------------------------------------------------------ 1.2.23 (K-03): mô hình nghe kho (CLAP)
# Studio tự tải mô hình nghe (~163 MB, Hugging Face) ở nền; lỗi (offline, mạng chặn HF, proxy) trước chỉ nằm trong tiến trình nền.
# clap_chi_muc ghi trạng thái (lý do + lúc thử lại, lùi dần) → bác sĩ hiện câu đó; Sửa = thử tải lại NGAY (bỏ qua lịch lùi).
# T4-16: có mô hình mà lần NGHE kho gần nhất lỗi (loi_nghe — tiến trình nền, stdout/stderr vào DEVNULL) cũng phải hiện, không ✓ im lặng;
# Sửa lúc đó = nghe lại ngay (chay(tai=False), tăng dần — phần đã nghe được giữ, trần như tải).
_DOC_CLAP = ("import sys,json;sys.path.insert(0,'v3');from kho import clap_chi_muc as c;t=c.trang_thai();"
             "print('CLAP'+json.dumps({k:t.get(k) for k in ('co_mo_hinh','giai_doan','loi','lan_sau','cau','lan_thu','loi_nghe')},"
             "ensure_ascii=False))")
_TAI_CLAP = ("import sys,json;sys.path.insert(0,'v3');from kho import clap_chi_muc as c;L=lambda m:print(m,flush=True);"
             "ok=c.tai_mo_hinh(log=L,ep=True);"
             "ma=(c.chay(tai=False,log=L) if c.trang_thai().get('loi_nghe') else 0) if ok else 2;"
             "print('CLAP'+json.dumps({'ok':bool(ok) and ma==0,'cau':c.trang_thai().get('cau')},ensure_ascii=False))")


def k_nghe_kho():
    """không bắt buộc: thiếu mô hình chỉ mất điểm 'nghe thật' khi tra SFX/nhạc — '·' kèm lý do, không bao giờ ✗"""
    if not os.path.isfile(VENV_PY):
        return None, "chưa có môi trường Python"
    rc, out = py_skill("-c", _DOC_CLAP, toi_da=60)
    j = _json_dong(out, "CLAP")
    if j is None:
        return None, "không đọc được trạng thái mô hình nghe: " + ((out.strip().splitlines() or [f"mã {rc}"])[-1])[:160]
    if j.get("co_mo_hinh"):
        if j.get("loi_nghe"):                         # T4-16: nghe kho nền lỗi → '·' kèm lý do (không ✗: tính năng tuỳ chọn)
            return None, (j.get("cau") or f"Lần nghe kho gần nhất lỗi: {j['loi_nghe']}") + " — Studio nghe tiếp ở nền lần mở sau; bấm Sửa để nghe lại ngay"
        return True, j.get("cau") or "đã có mô hình nghe"
    return None, (j.get("cau") or "chưa có mô hình nghe kho") + (" — bấm Sửa để thử tải lại ngay" if j.get("loi") else "")


def s_nghe_kho():
    rc, out = py_skill("-c", _TAI_CLAP, toi_da=1200)
    j = _json_dong(out, "CLAP")
    if j and j.get("ok"):
        return 0, out
    return (rc or 1), out + ("\n" + j["cau"] if j and j.get("cau") else "")


def tim_claude():
    """Đường dẫn THẬT của Claude Code. Bộ cài chính thức đặt ở ~/.local/bin/claude(.exe), bản npm là claude.cmd —
    cửa sổ PowerShell mới thường chưa có ~/.local/bin trong PATH, nên không bắt người dùng gõ tên lệnh."""
    them_path()
    exe = shutil.which("claude")
    if exe:
        return exe
    for p in ([os.path.expanduser(r"~\.local\bin\claude.exe"), os.path.join(os.environ.get("APPDATA", ""), "npm", "claude.cmd")] if WIN
              else [os.path.expanduser("~/.local/bin/claude"), "/opt/homebrew/bin/claude", "/usr/local/bin/claude"]):
        if os.path.isfile(p):
            return p
    return None


def tim_git_bash():
    pf = [os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", ""),
          os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")]
    for d in pf:
        b = os.path.join(d, "Git", "bin", "bash.exe")
        if d and os.path.isfile(b):
            return b
    g = shutil.which("git")
    if g:
        b = os.path.join(os.path.dirname(os.path.dirname(g)), "bin", "bash.exe")
        return b if os.path.isfile(b) else g
    return None


def k_git():
    """Claude Code trên Windows cần Git for Windows (Git Bash) để chạy lệnh."""
    if not WIN:
        return None, "không cần trên Mac"
    b = tim_git_bash()
    return (True, b) if b else (False, "chưa có Git for Windows — Claude Code cần nó để chạy lệnh")


GIT_API = "https://api.github.com/repos/git-for-windows/git/releases/latest"
GIT_DU_PHONG = "https://github.com/git-for-windows/git/releases/download/v2.47.1.windows.1/PortableGit-2.47.1-64-bit.7z.exe"


def _portable_git(api=GIT_API, du_phong=GIT_DU_PHONG):
    """1.2.23 (B-18): không có winget → PortableGit (bản chính thức, tự giải nén, không cần quyền quản trị) vào git_rieng();
    Claude Code tìm Git Bash qua git.exe trong PATH (them_path() đã thêm git_rieng()/cmd)."""
    import re
    url, sha = None, None
    try:
        j = json.loads(_doc_url(api, toi_da=30))
        for a in j.get("assets") or []:
            if re.match(r"^PortableGit-[\d.]+-64-bit\.7z\.exe$", str(a.get("name") or "")):
                url = a.get("browser_download_url")
                d = str(a.get("digest") or "")
                sha = d.split(":", 1)[1].lower() if d.startswith("sha256:") else None
                break
    except Exception as e:
        ghi(f"   không đọc được danh sách bản Git mới nhất ({type(e).__name__}) — dùng bản cố định")
    url = url or du_phong
    tep = os.path.join(cong_cu_rieng(), "PortableGit.7z.exe")
    ghi(f"   tải PortableGit ({url.rsplit('/', 1)[-1]}) …")
    ok, kq = _tai(url, tep, can_byte=1_200_000_000, du_tru=240)      # chừa 240 s cho giải nén SFX
    if not ok:
        return 1, kq
    if sha and sha != kq:
        os.remove(tep)
        return 1, "PortableGit tải về sai tổng kiểm sha256 (hỏng hoặc bị thay) — đã bỏ"
    dich = git_rieng()
    rc, out = chay([tep, "-o" + dich, "-y"], toi_da=900)          # 7-Zip SFX: -o<thư mục> -y (không hỏi)
    try:
        os.remove(tep)
    except OSError:
        pass
    them_path()
    if os.path.isfile(os.path.join(dich, "bin", "bash.exe")):
        return 0, f"đã giải PortableGit vào {dich}"
    return 1, f"giải nén PortableGit không thành công (mã {rc}): {out.strip()[-200:]}"


def s_git():
    rc, out = _winget("Git.Git", toi_da=WINGET_TOI_DA["git"])
    them_path()
    if rc == 0 and tim_git_bash():
        return rc, out
    ghi("   winget không cài được Git — tải PortableGit…")
    rc2, out2 = _portable_git()
    if rc2 == 0:
        return 0, out2
    return 1, (out.strip() + "\n" + out2 + "\nTải tay: https://git-scm.com/download/win (bản 64-bit), cài với mặc định "
               "rồi bấm 'Tự sửa tất cả' lại.").strip()


def k_claude_cai():
    exe = tim_claude()
    if not exe:
        return False, "chưa cài Claude Code"
    rc, out = chay([exe, "--version"], toi_da=60)
    return (rc == 0), (out.strip().splitlines() or [exe])[0] if rc == 0 else f"có {exe} nhưng không chạy được"


def s_claude_cai():
    """bộ cài chính thức của Anthropic — tự tải, không hỏi gì"""
    if WIN:
        return chay(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                     "irm https://claude.ai/install.ps1 | iex"], toi_da=1200)
    return chay(["bash", "-c", "curl -fsSL https://claude.ai/install.sh | bash"], toi_da=1200)


def k_claude():
    exe = tim_claude()
    if not exe:
        return False, "chưa cài Claude Code"
    rc, out = chay([exe, "auth", "status"], toi_da=30)
    try:
        j = json.loads(out[out.index("{"):out.rindex("}") + 1])
    except Exception:
        j = {}
    if j.get("loggedIn"):
        goi = j.get("subscriptionType") or ("API key" if "api" in str(j.get("authMethod", "")).lower() else "")
        return True, "đã đăng nhập" + (f" · gói {goi}" if goi else "")
    return False, "chưa đăng nhập — bấm “Đăng nhập Claude” trong Studio (đăng nhập bằng tài khoản Claude Pro/Max)"


def k_ban_quyen():
    # 1.2.23 (B-20): bỏ cửa sau «có tệp NGUOI-BAN là hợp lệ» — ai cũng tạo được tệp rỗng đó. Bác sĩ luôn hỏi ban_quyen.py (đường kiểm thẻ ký số).
    if not os.path.isfile(VENV_PY):
        return False, "chưa có môi trường Python"
    # 1.4.2 (L08-3): đọc `gac` (JSON có «loai») thay vì dòng chữ của `kiem` — chỉ khuyên «nhập mã» khi lý do THẬT là chưa kích hoạt /
    # mã-thẻ không dùng được; thiếu thư viện, chưa đồng ý điều khoản, gói bị sửa, gói tháng hết hạn… mỗi lý do một lời khuyên đúng việc.
    # Gói tháng hết hạn: «tb» của gac là LINK GIA HẠN KÈM MÃ bản quyền → không đưa vào bảng bác sĩ / gói chẩn đoán.
    rc, out = py_skill(os.path.join(SCRIPTS, "ban_quyen.py"), "gac", toi_da=60)
    j = None
    for dong in reversed(out.strip().splitlines()):
        dong = dong.strip()
        if dong.startswith("{"):
            try:
                j = json.loads(dong)
                break
            except ValueError:
                pass
    if not isinstance(j, dict):
        cuoi = out.strip().splitlines()[-1] if out.strip() else "?"
        return False, f"không đọc được tình trạng bản quyền (mã {rc}): {cuoi[-200:]}"
    ok, loai, tb = bool(j.get("ok")), str(j.get("loai") or ""), str(j.get("tb") or "").strip()
    if ok:
        return True, tb
    if loai == "het-han":
        return False, "gói tháng đã hết hạn — mở Studio, bấm «Gia hạn» để dùng tiếp"
    if loai == "dieu-khoan":
        return False, "chưa đồng ý Điều khoản sử dụng — mở Studio, đọc và bấm «Tôi đồng ý»"
    if loai in ("thieu-thu-vien", "toan-ven"):
        return False, tb                                 # lời đã nói đúng việc («Tự sửa tất cả» / cài lại từ link chính chủ)
    if tb.startswith("chưa kích hoạt"):
        return False, "chưa kích hoạt — nhập mã trong thư giao hàng ở Studio"
    if tb.startswith(("thẻ kích hoạt sai chữ ký", "thẻ không thuộc máy này", "tệp thẻ bản quyền trên máy bị hỏng — nhập lại mã")):
        return False, tb.split(" — ", 1)[0] + " — nhập lại mã trong thư giao hàng ở Studio"
    return False, tb                                     # thẻ quá hạn chờ mạng, đồng hồ lùi, thẻ ngoại tuyến hết hạn…: lời đã kèm cách làm


# 1.2.23 (D-08): bác sĩ KHÔNG còn hỏi nen_tang.whisper_thiet_bi() (bản cũ nạp large-v3-turbo lên CUDA tới 240 s) và KHÔNG còn
# mời cài cuBLAS/cuDNN ~1 GB (s_gpu cũ). Mục "gpu" báo: card, bộ mã hoá video đã thử, hạng máy, và nhận giọng kèm số đo THẬT của
# lõi (phan-cung.json → nang_luc.nhan_giong: giây/phút lời, model — đo trên CPU).
# D-08 đợt 2: thiết bị nhận giọng là THIẾT BỊ THẬT lõi sẽ dùng — gọi đúng `v3/doc/loi._thiet_bi(cfg)` (F-17: Windows + NVIDIA +
# cuBLAS 12 nạp được + ctranslate2 thấy card → "cuda"; còn lại "cpu" kèm lý do) trong tiến trình con có trần, KHÔNG nạp mô hình.
# Bản đợt 1 luôn ghi "CPU" → máy có cuBLAS bị báo sai thiết bị (chẩn đoán sai đảo chiều). Studio không tự cài thư viện CUDA.
_THU_GPU = ("import sys,json;sys.path.insert(0,sys.argv[1]);import nen_tang as NT;"           # 1.2.23 (B-21): thư mục scripts qua argv
            "print('GPU'+json.dumps({'nvidia':NT.nvidia(),'ma_hoa':NT._bo_ma_hoa()},ensure_ascii=False))")


def _gpu_tt():
    if not os.path.isfile(VENV_PY):
        return None
    rc, out = py_skill("-c", _THU_GPU, SCRIPTS, toi_da=300)
    return _json_dong(out, "GPU")


_TEN_TB = {"cpu": "CPU", "cuda": "card NVIDIA (CUDA)"}


def _mo_ta_nhan_giong(ng, model="", tb="cpu", ly_do=""):
    """dòng "nhận giọng": thiết bị THẬT lõi sẽ dùng (tb = kết quả v3/doc/loi._thiet_bi: "cpu" | "cuda" | None = chưa xác định được,
    ly_do = lý do loi._thiet_bi trả / lỗi khi hỏi) + số đo của lõi 1.3 (nang_luc.nhan_giong — luôn đo trên CPU)."""
    ng = ng if isinstance(ng, dict) else {}
    model = ng.get("model") or model
    ten = _TEN_TB.get(tb) or "chưa xác định được thiết bị"
    ly = f" — {str(ly_do)[:140]}" if ly_do and tb != "cuda" else ""
    tren_cpu = " trên CPU" if tb != "cpu" else ""            # số đo nang_luc là đo CPU — máy chạy CUDA thì nói rõ để không hiểu nhầm
    if ng.get("giay_moi_phut"):
        so = f"{float(ng['giay_moi_phut']):.0f}".replace(".", ",")
        return (f"nhận giọng: {ten} (faster-whisper{' ' + str(model) if model else ''}, đo{tren_cpu} {so} s máy cho 1 phút lời"
                + (", quá hạn đo" if ng.get("qua_han") else "") + ")" + ly)
    if ng.get("loi"):
        return f"nhận giọng: {ten} (faster-whisper) — lần đo{tren_cpu} lỗi: {str(ng['loi'])[:80]}" + ly
    return f"nhận giọng: {ten} (faster-whisper{' ' + str(model) if model else ''}; chưa đo — mục «Đo tốc độ máy»)" + ly


def k_gpu():
    """tăng tốc phần cứng — mã hoá video phần cứng/CPU (đã THỬ thật), hạng máy, nhận giọng (thiết bị THẬT theo v3/doc/loi._thiet_bi
    + số đo của lõi). Không bắt buộc, không có hàm sửa (1.2.23 D-08)."""
    tt = _gpu_tt()
    if not tt:
        return None, "chưa kiểm được (thiếu môi trường Python)"
    nv = tt.get("nvidia") or {}
    ng, model, them = {}, "", ""
    tb, tb_ly = None, "không đọc được hạng máy"
    try:                                                   # 1.3: hạng máy → công suất Studio dùng (Whisper, proxy, luồng, preset)
        rc_, out_ = py_skill("-c", _DOC_HANG, toi_da=120)
        j = _json_dong(out_, "HANG")
        if not j:
            tb_ly = ("quá thời gian đọc hạng máy" if rc_ == 124 else
                     "đọc hạng máy lỗi: " + ((out_ or "").strip().splitlines() or [f"mã {rc_}"])[-1][:140])
        if j:
            h, c = j["h"], j.get("c") or {}
            ng, model = j.get("ng") or {}, h.get("whisper") or ""
            tb, tb_ly = j.get("tb"), j.get("tb_ly_do") or ""
            if tb not in _TEN_TB:
                tb = None
            them = (f" · hạng máy {h['hang']}: nhận giọng {h['whisper']}, {h['sprite_luong']} luồng vẽ, proxy {h['proxy_cao']}p,"
                    f" x264 {h['x264_preset']} — vì {h.get('ly_do', '')}")
            if c:
                them += " · đo: " + _so_chuan(c)
    except Exception as e:
        them = f" · (không đọc được hạng máy: {type(e).__name__})"
    mo_ta = f"{_mo_ta_nhan_giong(ng, model, tb, tb_ly)} · mã hoá video: {tt.get('ma_hoa')}" + them
    if nv:
        mo_ta = f"{nv.get('ten')} (driver {nv.get('driver')}) · " + mo_ta
    return True, mo_ta


_DOC_HANG = ("import sys,json;sys.path.insert(0,'v3');import chung;h=chung.hang_may();pc=chung.phan_cung();c=pc.get('chuan');"
             "ng=(pc.get('nang_luc') or {}).get('nhan_giong') if isinstance(pc.get('nang_luc'),dict) else None\n"
             # D-08 đợt 2: thiết bị nhận giọng THẬT = đúng hàm lõi dùng khi nạp Whisper (không nạp mô hình); lỗi → None + lý do
             "try:\n"
             " from doc import loi as L\n"
             " w=chung.cau_hinh().get('whisper')\n"
             " tb,ly=L._thiet_bi(w if isinstance(w,dict) else {})\n"
             "except Exception as e:\n"
             " tb,ly=None,'không hỏi được lõi ('+type(e).__name__+': '+str(e)[:120]+')'\n"
             "print('HANG'+json.dumps({'h':h,'c':c if chung.chuan_con_dung(c) else None,'ng':ng,'tb':tb,'tb_ly_do':ly},ensure_ascii=False))")
_DOC_CHUAN = ("import sys,json;sys.path.insert(0,'v3');import chung;c=chung.phan_cung().get('chuan');"
              "print('CHUAN'+json.dumps({'c':c,'dung':chung.chuan_con_dung(c)},ensure_ascii=False))")
_DO_CHUAN = ("import sys,json,os;sys.path.insert(0,'v3');import chung;"
             "p=os.path.join(chung.duong('du_lieu'),'phan-cung.json');d=chung.doc_json(p) or {};"
             "d.pop('hwaccel_loi',None) and chung.ghi_json(p,d);"           # 1.2.19: đo lại = thử lại hwaccel với mọi nguồn
             "c=chung.do_chuan(lam_moi=True,log=lambda m:print(m,flush=True));"
             "h=chung.hang_may(ha_luong=False);print('CHUAN'+json.dumps({'c':c,'h':h},ensure_ascii=False))")
_PV = {"DmlExecutionProvider": "DirectML", "CoreMLExecutionProvider": "CoreML", "CPUExecutionProvider": "CPU", "CUDAExecutionProvider": "CUDA"}


def _json_dong(out, tien_to):
    for d in reversed((out or "").strip().splitlines()):
        if d.startswith(tien_to):
            try:
                return json.loads(d[len(tien_to):])
            except ValueError:
                return None
    return None


def _so_chuan(c):
    """4 số đo tốc độ → một dòng"""
    f = lambda x: f"{x:.1f}".replace(".", ",")
    ds = [f"x264 {f(c['x264_fps'])} fps" if c.get("x264_fps") else "x264 lỗi",
          f"MODNet {f(c['modnet_ms'])} ms/khung ({_PV.get(c.get('modnet_provider'), c.get('modnet_provider'))})" if c.get("modnet_ms") else "MODNet lỗi",
          (f"Whisper {f(c['whisper_giay'])} s/8 s lời (nạp {f(c.get('whisper_nap_giay') or 0)} s)" if c.get("whisper_giay")
           else f"Whisper quá {f(c['whisper_qua_han'])} s" if c.get("whisper_qua_han") else "Whisper: " + str(c.get("whisper_loi", "lỗi"))[:60]),
          f"ổ ghi {c['o_ghi_mb_s']} / đọc {c.get('o_doc_mb_s', '?')} MB/s" if c.get("o_ghi_mb_s") else "ổ lỗi"]
    return " · ".join(ds)


def k_chuan():
    """1.3: tốc độ THẬT của máy (đo một lần ~25 s) — hạng máy xếp theo đó thay vì chỉ theo thông số"""
    if not os.path.isfile(VENV_PY):
        return None, "chưa có môi trường Python"
    rc, out = py_skill("-c", _DOC_CHUAN, toi_da=60)
    j = _json_dong(out, "CHUAN")
    if j is None:
        return None, "không đọc được: " + (out.strip().splitlines() or ["?"])[-1][:160]
    c = j.get("c")
    if not c:
        return False, "chưa đo — bấm Sửa để đo (~25 giây, nên để máy rảnh); hạng máy đang xếp theo thông số"
    if not j.get("dung"):
        return False, f"số đo lúc {c.get('luc')} đã cũ (đổi ffmpeg / driver card / CPU) — đo lại"
    if c.get("do_luc_may_ban"):
        ban = max(c.get("ban_truoc") or 0, c.get("ban_sau") or 0)
        return None, (f"đã đo {c.get('luc')} nhưng lúc máy bận {ban:.0%} CPU — số có thể thấp hơn thật; "
                      f"đo lại khi rảnh: python studio/bac_si.py --chuan · " + _so_chuan(c))
    return True, f"đã đo {c.get('luc')} ({c.get('tong_giay')} s) · " + _so_chuan(c)


def s_chuan():
    """đo tốc độ thật (x264, MODNet, Whisper, ổ) → phan-cung.json mục "chuan"; hạng máy xếp lại theo đó"""
    rc, out = py_skill("-c", _DO_CHUAN, toi_da=180)
    j = _json_dong(out, "CHUAN")
    if j:
        h = j["h"]
        out = _so_chuan(j["c"]) + f"\nhạng máy {h['hang']}: {h.get('ly_do', '')}"
    return rc, out


def _doc_cau_hinh():
    """cau-hinh.json của skill → dict (không có / hỏng / không phải object → {}; nhận cả BOM của Notepad)"""
    try:
        with open(os.path.join(SKILL, "cau-hinh.json"), encoding="utf-8-sig") as f:
            c = json.load(f)
        return c if isinstance(c, dict) else {}
    except FileNotFoundError:
        return {}
    except Exception as e:
        ghi(f"   (không đọc được cau-hinh.json: {type(e).__name__}: {str(e)[:120]} — dùng mặc định)")
        return {}


def _duong_du_an():
    """thư mục dự án — CÙNG nguồn với lõi (v3/chung.duong("du_an")) và v2/chung.goc_du_an() (1.2.23 D-14): STUDIO_DU_AN (chạy thử) →
    cau-hinh.json v3.du_an (chuỗi khác rỗng) → mặc định theo hệ: Mac ~/Movies/studio-du-an (CapCut Mac chỉ đọc ~/Movies), Windows
    ~/Videos/studio-du-an. Bản cũ đọc khoá `du_an` ở GỐC cấu hình (lõi không dùng) và mặc định ~/Videos cả trên Mac → k_o_dia /
    k_onedrive đo sai thư mục. → (đường dẫn, cau-hinh dict)"""
    c = _doc_cau_hinh()
    p = (os.environ.get("STUDIO_DU_AN") or "").strip()
    if p:
        return os.path.expanduser(p), c
    v3 = c.get("v3") if isinstance(c.get("v3"), dict) else {}
    v = v3.get("du_an")
    if isinstance(v, str) and v.strip():
        return os.path.expanduser(v.strip()), c
    return os.path.expanduser("~/Movies/studio-du-an" if MAC else "~/Videos/studio-du-an"), c


def k_o_dia():
    tu_do = shutil.disk_usage(os.path.expanduser("~")).free / 1e9
    da, _ = _duong_du_an()
    chu = f"ổ hệ thống còn trống {tu_do:.0f} GB"
    try:
        d = da
        while d and not os.path.exists(d):
            nd = os.path.dirname(d)
            if nd == d:                       # 1.2.19: gốc ổ ngoài đã rút không tồn tại → dirname trả chính nó → không lặp vô hạn
                raise OSError(f"ổ chứa dự án không gắn: {da}")
            d = nd
        t2 = shutil.disk_usage(d).free / 1e9
        if os.path.splitdrive(d)[0].lower() != os.path.splitdrive(os.path.expanduser("~"))[0].lower():
            chu += f" · ổ dự án ({os.path.splitdrive(d)[0]}) còn {t2:.0f} GB"
        tu_do = min(tu_do, t2)
    except Exception:
        pass
    # 1.4.2 (L10-16): dữ liệu lõi v3 (chỉ mục kho, bộ đệm khúc, mô hình) và TEMP (ffmpeg ghi tạm) có thể nằm ở ổ khác — đầy ổ đó
    # cũng làm hỏng dựng mà trước đây không ai báo
    da_xet = {os.path.splitdrive(os.path.expanduser("~"))[0].lower()}
    try:
        da_xet.add(os.path.splitdrive(d)[0].lower())
    except Exception:
        pass
    cac = []
    try:
        import don_rac as _dr
        cac.append(("dữ liệu lõi", _dr.du_lieu_v3()))
    except Exception:
        pass
    cac.append(("thư mục tạm", os.environ.get("TEMP") or os.environ.get("TMPDIR") or ""))
    for nhan, p in cac:
        try:
            if not p or not os.path.exists(p):
                continue
            o = os.path.splitdrive(os.path.abspath(p))[0].lower()
            if o in da_xet:
                continue
            da_xet.add(o)
            t3 = shutil.disk_usage(p).free / 1e9
            chu += f" · ổ {nhan} ({o.upper()}) còn {t3:.0f} GB"
            tu_do = min(tu_do, t3)
        except Exception:
            pass
    return (True if tu_do >= 10 else None if tu_do >= 4 else False), chu + (" — dưới 4 GB sẽ không dựng được video dài" if tu_do < 4 else "")


def k_he_may():
    """1.2.19 (E5): hệ máy có hỗ trợ không"""
    he = f"{platform.system()} {platform.release()} {platform.machine()}"
    if WIN_ARM:
        return False, he + " — Windows ARM chưa được hỗ trợ (thiếu thư viện tách người/nhận giọng bản ARM); dùng máy Windows x64 hoặc Mac M1+"
    if MAC and not MAC_ARM:
        return None, he + " — Mac Intel: chạy được, tách người bằng CPU (chậm)"
    if LINUX:                                              # 1.2.23 (C-07): quyết định 14/11 — Linux chưa hỗ trợ (không chặn chạy)
        return None, he + " — Linux chưa được hỗ trợ chính thức — dùng Windows hoặc macOS (không có bộ cài, không hỗ trợ CapCut)"
    return True, he


def k_kho_bo_mua():
    """1.2.19 (E): thư mục kho mua thêm còn ở đúng chỗ không (dời ổ / rút USB → mọi nhạc, SFX mất mà không ai báo)"""
    _, c = _duong_du_an()
    bm = (c.get("kho") if isinstance(c.get("kho"), dict) else {}).get("bo_mua")
    if not bm:
        return None, "không khai báo kho mua thêm (chỉ dùng bộ đi kèm)"
    bm = os.path.expanduser(bm)
    if os.path.isdir(bm):
        return True, f"kho mua thêm ở {bm}"
    return False, f"KHÔNG THẤY thư mục kho mua thêm {bm} — đã dời/rút ổ? Sửa cau-hinh.json → kho.bo_mua rồi Lập lại chỉ mục ở tab Kho"


def k_onedrive():
    """1.2.19 (E11): thư mục dự án nằm trong OneDrive → đồng bộ hàng GB cache lên mây, chậm và đầy"""
    da, _ = _duong_du_an()
    if "onedrive" in da.lower():
        return None, f"thư mục dự án {da} nằm trong OneDrive — nên đổi cau-hinh.json mục v3 → du_an sang ổ ngoài OneDrive (một ổ khác, ngoài thư mục OneDrive)"
    return True, "thư mục dự án không bị OneDrive đồng bộ"


def k_trinh_duyet():
    """1.2.19 (E7): lớp web (3D three.js) cần Edge/Chrome/Chromium"""
    ung = []
    if WIN:
        for p in (os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
                  os.path.join(os.environ.get("ProgramFiles", ""), "Google", "Chrome", "Application", "chrome.exe"),
                  os.path.join(os.environ.get("LOCALAPPDATA", ""), "Google", "Chrome", "Application", "chrome.exe")):
            if p and os.path.isfile(p):
                ung.append(p)
    elif MAC:
        for p in ("/Applications/Google Chrome.app", "/Applications/Microsoft Edge.app", "/Applications/Chromium.app"):
            if os.path.exists(p):
                ung.append(p)
    else:
        for c in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge"):
            if shutil.which(c):
                ung.append(c)
    return (True, "có " + os.path.basename(ung[0])) if ung else (None, "không thấy Edge/Chrome — lớp web 3D sẽ bị bỏ, video vẫn dựng được")


# ma, tên, hàm kiểm, hàm sửa (None = người dùng tự làm), bắt buộc
MUC = [
    ("utf8", "Python đọc chữ có dấu (UTF-8)", k_utf8, s_utf8, True),
    ("ffmpeg", "ffmpeg (cắt ghép video)", k_ffmpeg, s_ffmpeg, True),
    ("uv", "uv (cài Python cho skill)", k_uv, s_uv, True),
    ("venv", "Môi trường Python của skill", k_venv, s_venv, True),
    ("goi", "Thư viện Python đúng phiên bản", k_goi, s_goi, True),
    ("nhan_giong", "Nhận dạng giọng nói", k_nhan_giong, s_goi, True),
    ("ocr", "OCR học mẫu (đọc chữ trong video mẫu)", k_ocr, s_ocr, False),                  # 1.2.23 (T4-02)
    ("kho", "Kho tài nguyên sạch", k_kho, s_cai_dat, True),
    ("kho_v3", "Chỉ mục kho (tra tài nguyên theo nghĩa)", k_kho_v3, s_kho_v3, True),
    ("ban_do_kho", "Bản đồ kho (xếp loại nhạc / SFX / nền)", k_ban_do_kho, s_ban_do_kho, False),
    ("bo_qua", "Bộ tài nguyên quà tặng", k_bo_qua, s_bo_qua, False),
    ("yt_dlp", "Tải video mẫu từ link (yt-dlp)", k_ytdlp, s_ytdlp, False),                     # 1.2.23 (C-29)
    ("nghe_kho", "Mô hình nghe kho (CLAP, tuỳ chọn)", k_nghe_kho, s_nghe_kho, False),          # 1.2.23 (K-03)
    ("lam_dep", "Bộ làm đẹp theo mặt (tuỳ chọn)", k_lam_dep, s_lam_dep, False),               # 1.4.2
    ("git", "Git for Windows (Claude Code cần)", k_git, s_git, True),
    ("claude_cai", "Claude Code đã cài", k_claude_cai, s_claude_cai, True),
    ("claude", "Đăng nhập Claude", k_claude, None, True),
    ("ban_quyen", "Bản quyền skill", k_ban_quyen, None, True),
    ("o_dia", "Dung lượng ổ đĩa", k_o_dia, None, False),
    ("he_may", "Hệ máy", k_he_may, None, False),
    ("kho_bo_mua", "Thư mục kho mua thêm", k_kho_bo_mua, None, False),
    ("onedrive", "Thư mục dự án ngoài OneDrive", k_onedrive, None, False),
    ("trinh_duyet", "Trình duyệt cho lớp web 3D", k_trinh_duyet, None, False),
    ("chuan_may", "Đo tốc độ máy (xếp hạng công suất)", k_chuan, s_chuan, False),
    ("gpu", "Tăng tốc phần cứng (mã hoá video · nhận giọng)", k_gpu, None, False),      # 1.2.23 (D-08): không còn s_gpu
]


def kiem():
    them_path()
    kq = []
    for ma, ten, fk, fs, bat_buoc in MUC:
        try:
            ok, chi_tiet = fk()
        except Exception as e:
            ok, chi_tiet = False, f"lỗi khi kiểm: {e}"
        kq.append({"ma": ma, "ten": ten, "ok": ok, "chi_tiet": chi_tiet, "sua_duoc": fs is not None, "bat_buoc": bat_buoc})
    return kq


def _loi_chu(e):
    if isinstance(e, subprocess.TimeoutExpired):
        return f"quá thời gian ({int(e.timeout or 0)} s) khi chạy {' '.join(map(str, e.cmd[:3])) if isinstance(e.cmd, (list, tuple)) else e.cmd}"
    return f"{type(e).__name__}: {e}"


def sua(chi=None):
    """sửa lần lượt, kiểm lại sau mỗi lần — thứ tự đã sắp để mục sau dựa vào mục trước.
    1.2.23 (B-19): chi = danh sách mã mục (vd ["gpu"]) → chỉ xét các mục đó, và mục tuỳ chọn (kiểm trả None) có hàm sửa thì SỬA
    (người dùng bấm rõ). Mặc định (None) giữ như cũ: "Tự sửa tất cả" bỏ qua mục tuỳ chọn.
    1.2.23 (B-22): hàm sửa / kiểm lại ném lỗi (quá giờ, tệp bị khoá…) → ghi «✗ Chưa sửa được» kèm lỗi rồi đi tiếp mục sau.
    1.2.23 (B-18): mục có trong TRAN_MUC chạy trong ngân sách thời gian riêng (mọi lệnh/tải bên trong bị cắt theo hạn chót)."""
    them_path()
    da_cai_dat = False
    chi = set(chi or [])
    if chi and not chi & {m[0] for m in MUC}:
        ghi(f"✗ Không có mục nào tên {', '.join(sorted(chi))} — các mục: {', '.join(m[0] for m in MUC)}")
        return
    for ma, ten, fk, fs, _ in MUC:
        if chi and ma not in chi:
            continue
        try:
            ok, ct = fk()
        except Exception as e:
            ok, ct = False, f"lỗi khi kiểm: {_loi_chu(e)}"
        sua_tuy_chon = bool(chi) and ok is None and fs is not None
        if ok or (ok is None and not sua_tuy_chon) or fs is None:          # None = tuỳ chọn / chưa áp dụng
            ghi(f"{'✓' if ok else '·' if ok is None else '✗'} {ten}: {ct}")
            continue
        if fs is s_cai_dat and da_cai_dat:
            ghi(f"✗ {ten}: {ct} (bộ cài đã chạy nhưng chưa khắc phục được)")
            _bao_loi(ma, ten, f"{ct} (bộ cài đã chạy nhưng chưa khắc phục được)")
            continue
        ghi(f"→ Đang sửa: {ten} ({ct})…")
        if ma in TRAN_MUC:                                   # 1.2.23 (B-18): ngân sách nội bộ < trần server cho mục này
            _HET.update(luc=time.time() + TRAN_MUC[ma], ma=ma)
        try:
            rc, out = fs()
        except Exception as e:
            rc, out = 1, f"lỗi khi sửa: {_loi_chu(e)}"
        finally:
            _HET.update(luc=None, ma="")                     # kiểm lại / mục sau không bị cắt theo hạn của mục này
        da_cai_dat = da_cai_dat or fs is s_cai_dat
        them_path()
        try:
            ok2, ct2 = fk()
        except Exception as e:
            ok2, ct2 = False, f"lỗi khi kiểm lại: {_loi_chu(e)}"
        ghi(f"{'✓ Đã sửa' if ok2 else '✗ Chưa sửa được'}: {ten} — {ct2}")
        if not ok2 and str(out or "").strip():
            ghi("   " + "\n   ".join(str(out).strip().splitlines()[-6:]))
        if not ok2:
            _bao_loi(ma, ten, ct2, rc, out)


def _bao_loi(ma, ten, ly_do, rc=None, out=""):
    """1.2.23 (BAO-LOI): mục vẫn hỏng sau khi Tự sửa → hàng chờ báo lỗi (scripts/bao_loi.py tự làm sạch đường dẫn / khoá, gộp trùng,
    chỉ gửi khi người dùng cho phép). Không bao giờ làm hỏng lượt sửa."""
    try:
        if SCRIPTS not in sys.path:
            sys.path.insert(0, SCRIPTS)
        import bao_loi
        duoi = "\n".join(str(out or "").strip().splitlines()[-12:])
        bao_loi.ghi("bac_si", f"{ma} ({ten}) vẫn hỏng sau khi tự sửa — {ly_do}" + (f" · mã {rc}" if rc is not None else "")
                    + (f"\n{duoi}" if duoi else ""), buoc=ma)
    except Exception:
        pass


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    if "--sua" in sys.argv:
        # 1.2.23 (B-19): --muc gpu[,khac] → chỉ sửa các mục đó, kể cả mục tuỳ chọn (vd bật GPU cho nhận giọng)
        chi = sys.argv[sys.argv.index("--muc") + 1].split(",") if "--muc" in sys.argv[:-1] else None
        sua(chi)
        ghi("XONG")
    elif "--chuan" in sys.argv:                          # đo lại tốc độ máy (kể cả khi đã đo) — nên chạy lúc máy rảnh
        rc, out = s_chuan()
        ghi(out.strip())
        ok, ct = k_chuan()
        ghi(f"{'✓' if ok else '·' if ok is None else '✗'} Đo tốc độ máy: {ct}")
    else:
        kq = kiem()
        if "--json" in sys.argv:
            print(json.dumps(kq, ensure_ascii=False))
        else:
            for x in kq:
                ghi(f"{'✓' if x['ok'] else '·' if x['ok'] is None else '✗'} {x['ten']}: {x['chi_tiet']}")
