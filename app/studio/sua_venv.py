#!/usr/bin/env python3
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""TỰ CHỮA môi trường Python của skill (.venv) khi "gốc" Python biến mất (1.2.12).

Lỗi khách hay gặp: bấm app ngoài Desktop → "Python Launcher is sorry to say… No Python at
…\\uv\\python\\cpython-3.12.15-windows-x86_64-none\\pythonw.exe". Nguyên nhân: .venv do uv tạo ghi cứng ĐƯỜNG DẪN BẢN VÁ
(3.12.15) vào pyvenv.cfg; khi uv nâng/gỡ bản đó, .venv mất gốc dù toàn bộ thư viện vẫn còn.
Cách chữa: trỏ pyvenv.cfg sang một Python 3.12 khác còn trên máy (ưu tiên thư mục "3.12" cố định của uv — không đổi khi
nâng bản vá); thiếu hẳn thì `uv python install 3.12`. Cùng 3.12 nên thư viện đã cài dùng lại được, không phải cài lại.

1.2.23:
  - B-27 macOS: venv POSIX có `home` = thư mục …/bin và chạy qua symlink .venv/bin/python → trình thông dịch gốc. Trước đây
    ghi `home` = thư mục gốc (sai), không sửa symlink gãy mà vẫn báo "đã trỏ sang…" → bác sĩ bỏ qua bộ cài, venv hỏng mãi.
    Nay ghi đúng …/bin, trỏ lại symlink, và CHỈ báo thành công khi chạy thử python của .venv được.
  - T1-20: `uv python install` quá hạn → trả (False, lý do) thay vì ném TimeoutExpired; pyvenv.cfg ghi NGUYÊN TỬ (tệp tạm +
    fsync + os.replace) và giữ pyvenv.cfg.bak; tệp rỗng/mất dòng home (mất điện lúc ghi bản cũ) → dựng lại từ .bak.

    python studio/sua_venv.py          # kiểm + chữa, in kết quả
    python studio/sua_venv.py --kiem   # chỉ kiểm
Studio ngoài Desktop dùng bộ mở studio/mo_studio.vbs (cùng logic, không cần Python) nên tự chữa trước khi mở.
"""
import os, re, glob, shutil, subprocess, sys, tempfile, time
from moi_truong import python_da_chon

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SELECTED_PYTHON = python_da_chon()
VENV = os.path.dirname(os.path.dirname(SELECTED_PYTHON)) if SELECTED_PYTHON else os.path.join(SKILL, ".venv")
CFG = os.path.join(VENV, "pyvenv.cfg")
WIN = os.name == "nt"
EXE = "python.exe" if WIN else os.path.join("bin", "python3")
MINOR = "3.12"
TOI_DA_CAI = 900                    # giây tối đa cho `uv python install` (mạng chậm) — quá thì dừng và báo, không treo
DATA = os.path.expanduser(os.environ.get("STUDIO_DATA") or "~/.studio-edit-video")
_RE_HOME = re.compile(r"(?m)^\s*home\s*=\s*(.+?)\s*$")
_KHONG_CUA_SO = 0x08000000 if WIN else 0


def _han():
    return f"{TOI_DA_CAI // 60} phút" if TOI_DA_CAI >= 60 else f"{TOI_DA_CAI} giây"


def _bak():
    return CFG + ".bak"


def _venv_py():
    """trình thông dịch của .venv (Windows: bộ khởi chạy Scripts\\python.exe; macOS: symlink bin/python)"""
    return os.path.join(VENV, "Scripts", "python.exe") if WIN else os.path.join(VENV, "bin", "python")


def _doc(p):
    try:
        with open(p, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def doc_cfg():
    return _doc(CFG)


def goc():
    m = _RE_HOME.search(doc_cfg())
    return m.group(1) if m else None


def _home_cua(thu_muc):
    """thư mục Python (một phần tử ung_vien) → giá trị `home` đúng chuẩn venv: Windows = chính thư mục có python.exe;
    macOS = thư mục bin bên trong (B-27)"""
    return thu_muc if WIN else os.path.join(thu_muc, "bin")


def _thu_muc_cua_home(home):
    """`home` → thư mục Python để so với ung_vien() (macOS bỏ đuôi /bin)"""
    if WIN or not home:
        return home
    h = home.rstrip("/")
    return os.path.dirname(h) if os.path.basename(h) == "bin" else h


def goc_ok():
    g = goc()
    if not g or not os.path.isfile(os.path.join(g, "python.exe" if WIN else "python3")):
        return False
    if WIN:
        return True
    # B-27: venv macOS chạy qua symlink bin/python(3) → trình thông dịch gốc; link gãy thì venv chết dù `home` đúng
    return os.path.exists(os.path.join(VENV, "bin", "python")) and os.path.exists(os.path.join(VENV, "bin", "python3"))


def _thu_muc_uv():
    ds = [os.environ.get("UV_PYTHON_INSTALL_DIR", "")]
    if WIN:
        ds.append(os.path.join(os.environ.get("APPDATA", ""), "uv", "python"))
    else:
        ds.append(os.path.expanduser("~/.local/share/uv/python"))
    return [d for d in ds if d and os.path.isdir(d)]


def _vi(ten):
    m = re.search(r"cpython-3\.12\.(\d+)", ten)
    return int(m.group(1)) if m else -1


def ung_vien():
    """các thư mục Python 3.12 còn chạy được — thư mục 'cpython-3.12-…' cố định của uv đứng đầu"""
    out = []
    for d in _thu_muc_uv():
        co_dinh = [p for p in glob.glob(os.path.join(d, "cpython-3.12-*")) if os.path.isfile(os.path.join(p, EXE))]
        va = sorted((p for p in glob.glob(os.path.join(d, "cpython-3.12.*")) if os.path.isfile(os.path.join(p, EXE))),
                    key=lambda p: _vi(os.path.basename(p)), reverse=True)
        out += [p for p in co_dinh if "freethreaded" not in p] + [p for p in va if "freethreaded" not in p]
    if WIN:
        he = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Python", "Python312")
        if os.path.isfile(os.path.join(he, "python.exe")):
            out.append(he)
    return out


def _phien_ban(thu_muc):
    try:
        r = subprocess.run([os.path.join(thu_muc, EXE), "-c", "import sys;print('%d.%d.%d'%sys.version_info[:3])"],
                           capture_output=True, text=True, timeout=30, creationflags=_KHONG_CUA_SO)
        return r.stdout.strip() or None
    except (OSError, subprocess.SubprocessError) as e:
        print(f"  (không đọc được phiên bản Python ở {thu_muc}: {e} — giữ nguyên dòng version_info)", file=sys.stderr)
        return None


def _ghi_nguyen_tu(duong, s):
    """T1-20: ghi tệp tạm cùng thư mục → fsync → os.replace. Mất điện giữa chừng thì tệp cũ còn nguyên, không bao giờ rỗng.
    Windows: tệp đích đang bị diệt virus / tiến trình khác giữ → thử lại vài lần rồi mới báo lỗi (OSError)."""
    fd, tam = tempfile.mkstemp(prefix=".pyvenv-", suffix=".tam", dir=os.path.dirname(duong) or ".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(s)
            f.flush()
            os.fsync(f.fileno())
        for lan in range(5):
            try:
                os.replace(tam, duong)
                break
            except PermissionError:
                if lan == 4:
                    raise
                time.sleep(0.3)
    except BaseException:
        try:
            os.remove(tam)
        except OSError:
            pass
        raise


def _dich_trong(thu_muc):
    """trình thông dịch thật trong thư mục Python (macOS) — đi qua chính thu_muc (không realpath) để giữ thư mục 3.12 cố định"""
    for t in ("python" + MINOR, "python3"):
        p = os.path.join(thu_muc, "bin", t)
        if os.path.isfile(p):
            return p
    return None


def _ten_link():
    return ("python", "python3", "python" + MINOR)


def _dat_link(p, dich):
    tam = f"{p}.tam-{os.getpid()}"
    if os.path.lexists(tam):
        os.remove(tam)
    os.symlink(dich, tam)
    os.replace(tam, p)


def _noi_lai_symlink(thu_muc):
    """B-27 (macOS): trỏ các symlink .venv/bin/python, python3, python3.12 đang chỉ ra NGOÀI venv (hoặc gãy/thiếu) sang
    trình thông dịch trong thu_muc. Link nội bộ (python3 → python) giữ nguyên. Tệp thật (venv --copies) không đụng.
    Lỗi → OSError có lời rõ."""
    dich = _dich_trong(thu_muc)
    if not dich:
        raise OSError(f"không thấy trình thông dịch Python {MINOR} trong {os.path.join(thu_muc, 'bin')}")
    bin_v = os.path.join(VENV, "bin")
    if not os.path.isdir(bin_v):
        raise OSError(f"thiếu thư mục {bin_v} — .venv không trọn, cần chạy lại bộ cài")
    ten_ds = _ten_link()
    for ten in ten_ds:
        p = os.path.join(bin_v, ten)
        if os.path.islink(p):
            if os.readlink(p) in ten_ds:               # link nội bộ cùng thư mục
                continue
            _dat_link(p, dich)
    for ten in ten_ds:                                 # còn gãy/thiếu (vd python3 → python mà python mất) → trỏ thẳng
        p = os.path.join(bin_v, ten)
        if not os.path.exists(p):
            if os.path.lexists(p) and not os.path.islink(p):
                raise OSError(f"{p} hỏng mà không phải symlink — cần chạy lại bộ cài")
            _dat_link(p, dich)


def _chup():
    """chụp trạng thái để trả lại nếu đổi gốc mà python của .venv không chạy được"""
    links = {}
    if not WIN:
        for ten in _ten_link():
            p = os.path.join(VENV, "bin", ten)
            links[ten] = os.readlink(p) if os.path.islink(p) else None
    return {"cfg": doc_cfg(), "links": links}


def _khoi_phuc(chup):
    """→ None nếu trả lại được, ngược lại là lời lỗi"""
    try:
        if chup["cfg"]:
            _ghi_nguyen_tu(CFG, chup["cfg"])
        for ten, dt in chup["links"].items():
            if dt is not None:
                _dat_link(os.path.join(VENV, "bin", ten), dt)
        return None
    except OSError as e:
        return str(e)


def ghi_goc(thu_muc):
    """trỏ `home` của .venv sang thư mục Python `thu_muc` (một phần tử ung_vien()) → phiên bản (hoặc None).
    Ghi nguyên tử, giữ bản trước ở pyvenv.cfg.bak; pyvenv.cfg rỗng/mất dòng home → dựng lại từ .bak (T1-20).
    macOS: `home` = thu_muc/bin và trỏ lại symlink bin/python* (B-27). Lỗi ghi → OSError."""
    s = doc_cfg()
    if _RE_HOME.search(s):
        _ghi_nguyen_tu(_bak(), s)                      # chỉ lưu .bak khi bản hiện tại còn lành
    else:
        b = _doc(_bak())
        if _RE_HOME.search(b):
            s = b
    home = _home_cua(thu_muc)
    if _RE_HOME.search(s):
        s = re.sub(r"(?m)^(\s*home\s*=\s*).*$", lambda m: m.group(1) + home, s, count=1)
    else:                                              # không có cả .bak → thêm dòng home thay vì để tệp hỏng
        s = (s.rstrip("\n") + "\n" if s.strip() else "") + f"home = {home}\n"
    v = _phien_ban(thu_muc)
    if v:
        if re.search(r"(?m)^\s*version_info\s*=", s):
            s = re.sub(r"(?m)^(\s*version_info\s*=\s*).*$", lambda m: m.group(1) + v, s)
        else:
            s = s.rstrip("\n") + f"\nversion_info = {v}\n"
    _ghi_nguyen_tu(CFG, s)
    if not WIN:
        _noi_lai_symlink(thu_muc)
    return v


def _chay_thu():
    """chạy thử python của .venv → (ok, chi tiết). Chỉ khi chạy được mới coi là đã chữa."""
    py = _venv_py()
    env = dict(os.environ)
    for k in ("PYTHONHOME", "PYTHONPATH", "__PYVENV_LAUNCHER__"):
        env.pop(k, None)
    try:
        r = subprocess.run([py, "-c", "import sys, encodings; print(sys.prefix)"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60, env=env, creationflags=_KHONG_CUA_SO)
    except subprocess.TimeoutExpired:
        return False, "chạy thử python của .venv quá 60 giây không xong"
    except OSError as e:
        return False, f"không chạy được {py}: {e}"
    if r.returncode:
        return False, f"python của .venv lỗi (mã {r.returncode}): {((r.stderr or r.stdout) or '').strip()[-300:]}"
    return True, r.stdout.strip()


def _ghi_nhat_ky(dong):
    try:
        os.makedirs(DATA, exist_ok=True)
        with open(os.path.join(DATA, "sua-loi.md"), "a", encoding="utf-8") as f:
            f.write(f"- {time.strftime('%Y-%m-%d %H:%M')} · {dong}\n")
    except OSError as e:
        print(f"  (không ghi được nhật ký sửa lỗi vào {DATA}: {e})", file=sys.stderr)


def _uv():
    ds = [shutil.which("uv")]
    if WIN:
        la = os.environ.get("LOCALAPPDATA", "")
        ds += [os.path.join(la, "Microsoft", "WinGet", "Links", "uv.exe"), os.path.expanduser(r"~\.local\bin\uv.exe")]
        ds += glob.glob(os.path.join(la, "Microsoft", "WinGet", "Packages", "astral-sh.uv*", "uv.exe"))
    return next((d for d in ds if d and os.path.isfile(d)), None)


def _chot(g, dich):
    """gốc đang chạy được nhưng là bản vá 3.12.x → chốt sang thư mục 3.12 cố định; hỏng thì trả lại như cũ"""
    chup = _chup()
    try:
        ghi_goc(dich)
        ok, ct = _chay_thu()
    except OSError as e:
        ok, ct = False, f"ghi pyvenv.cfg/symlink lỗi: {e}"
    if ok:
        return True, f"đã chốt gốc sang {os.path.basename(dich)} (không gãy khi uv nâng bản vá)"
    loi = _khoi_phuc(chup)
    _ghi_nhat_ky(f"CHỐT GỐC .venv sang {dich} không được ({ct}) — "
                 + ("đã trả lại gốc cũ" if loi is None else f"KHÔNG trả lại được: {loi}"))
    if loi is None:
        return True, f"gốc Python còn: {g} (thử chốt sang {os.path.basename(dich)} không được: {ct} — giữ nguyên gốc cũ)"
    return False, (f"thử chốt gốc sang {os.path.basename(dich)} hỏng ({ct}) và không trả lại được gốc cũ ({loi})"
                   " — cần chạy lại bộ cài")


def chua(cai_neu_thieu=True):
    """→ (ok, mô tả). Gốc còn → chỉ 'chốt' sang thư mục 3.12 cố định nếu có; mất → trỏ sang ứng viên / cài 3.12 bằng uv.
    ok=True CHỈ khi python của .venv chạy được (hoặc gốc vốn còn nguyên); lỗi (quá hạn, không ghi được…) → (False, lý do)."""
    if SELECTED_PYTHON:
        ok = goc_ok()
        return ok, ("gốc Python đã chọn còn: " if ok else "gốc Python đã chọn bị thiếu: ") + str(goc())
    if not os.path.isfile(CFG):
        return False, "chưa có môi trường Python của skill (.venv) — chạy bộ cài"
    if goc_ok():
        g = goc()
        hien = _thu_muc_cua_home(g)
        cd = [p for p in ung_vien() if os.path.basename(p).startswith("cpython-3.12-")]
        if (cd and re.search(r"cpython-3\.12\.\d+", os.path.basename(hien))
                and os.path.normcase(cd[0]) != os.path.normcase(hien)):
            return _chot(g, cd[0])
        return True, f"gốc Python còn: {g}"
    cu = goc()
    uv_ = ung_vien()
    them = ""
    if not uv_ and cai_neu_thieu:
        uv = _uv()
        if not uv:
            them = " (máy chưa có uv để tự cài)"
        else:
            try:
                r = subprocess.run([uv, "python", "install", MINOR], capture_output=True, text=True, encoding="utf-8",
                                   errors="replace", timeout=TOI_DA_CAI, creationflags=_KHONG_CUA_SO)
            except subprocess.TimeoutExpired:          # T1-20: run() đã tự dừng uv; báo rõ thay vì văng traceback
                _ghi_nhat_ky(f"TỰ CHỮA .venv: `uv python install {MINOR}` quá {_han()} — đã dừng")
                return False, (f"gốc Python mất ({cu}); tải Python {MINOR} bằng uv quá {_han()} chưa xong "
                               "(mạng chậm/chập chờn hoặc proxy chặn) — đã dừng tải; kiểm tra mạng rồi bấm sửa lại")
            except OSError as e:
                return False, f"gốc Python mất ({cu}); không chạy được uv ({uv}): {e}"
            uv_ = ung_vien()
            if not uv_:
                them = f" — uv báo (mã {r.returncode}): {((r.stderr or r.stdout) or '').strip()[-300:]}"
    if not uv_:
        return False, f"gốc Python mất ({cu}) và không tìm/cài được Python {MINOR}{them}"
    loi = []
    for ung in uv_:
        try:
            v = ghi_goc(ung)
        except OSError as e:
            loi.append(f"{os.path.basename(ung)}: không ghi được ({e})")
            continue
        ok, ct = _chay_thu()
        if ok:
            _ghi_nhat_ky(f"TỰ CHỮA .venv: gốc {cu} mất → {ung} ({v})")
            return True, (f"gốc cũ mất ({os.path.basename(_thu_muc_cua_home(cu) or '?')}) → "
                          f"đã trỏ sang {os.path.basename(ung)} ({v or 'chưa đọc được phiên bản'})")
        loi.append(f"{os.path.basename(ung)}: {ct}")
    _ghi_nhat_ky(f"TỰ CHỮA .venv KHÔNG được: gốc {cu} mất; " + "; ".join(loi))
    return False, (f"gốc Python mất ({cu}); trỏ sang Python {MINOR} trên máy vẫn không chạy được .venv "
                   f"({'; '.join(loi)}) — cần chạy lại bộ cài")


if __name__ == "__main__":
    if "--kiem" in sys.argv:
        print("ok" if goc_ok() else "HỎNG", goc())
    else:
        ok, mt = chua()
        print(("✓ " if ok else "✗ ") + mt)
        sys.exit(0 if ok else 1)
