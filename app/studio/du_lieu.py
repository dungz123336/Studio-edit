# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""Lớp dữ liệu của Studio — chỉ ĐỌC não/kho của skill, và ghi những thứ của riêng Studio.

Studio là bàn làm việc, không phải bộ não: nó không sửa luật, không đánh dấu bước của phiếu,
không tự chọn hiệu ứng. Mọi quyết định dựng vẫn do Claude làm theo skill (nao/ + quy trình 12 bước).

Ghi được:
  - hồ sơ mới (gọi đúng `nao.py ho-so tao`, rồi điền màu/tên kênh người dùng chọn)
  - cau-hinh.json / phong-cach.md / anh-bia.md / nguon-hoc.json của hồ sơ khi người dùng sửa trên Studio
  - dữ liệu riêng của Studio (các việc + lời trò chuyện) ở STUDIO_DATA, ngoài thư mục skill
"""
import contextlib, glob, hashlib, json, os, re, subprocess, sys, threading, time, unicodedata
from moi_truong import python_da_chon

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCRIPTS = os.path.join(SKILL, "scripts")
NAO = os.path.join(SKILL, "nao")
CN = os.path.join(NAO, "ca-nhan")
KT = os.path.join(NAO, "kien-thuc")
DATA = os.path.expanduser(os.environ.get("STUDIO_DATA") or "~/.studio-edit-video")
VIEC = os.path.join(DATA, "viec")
TAI_LEN = os.path.join(DATA, "tai-len")
KHOA = os.path.join(DATA, ".khoa")
WIN = os.name == "nt"
KHONG_CUA_SO = 0x08000000 if WIN else 0
for d in (VIEC, TAI_LEN):
    os.makedirs(d, exist_ok=True)


def py_skill():
    """Use the running selected environment before the original skill default."""
    selected = python_da_chon()
    if selected:
        return selected
    p = os.path.join(SKILL, ".venv", "Scripts", "python.exe") if WIN else os.path.join(SKILL, ".venv", "bin", "python")
    return p if os.path.isfile(p) else sys.executable


def env_con(**them):
    """1.2.21 (1a): môi trường cho MỌI tiến trình con của Studio — UTF-8, STUDIO_DATA, STUDIO_CPU_ONLY=1 khi cai_dat.tang_toc=cpu,
    STUDIO_FFMPEG_IM_TOI_DA (giây ffmpeg không tiến = treo, lõi đọc)."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", STUDIO_DATA=DATA)
    cd = cai_dat()
    if cd.get("tang_toc") == "cpu":
        env["STUDIO_CPU_ONLY"] = "1"
    else:
        env.pop("STUDIO_CPU_ONLY", None)
    try:                                                        # R1: cai-dat.json sửa tay hỏng không được làm MỌI tiến trình con nổ
        im = int(float(cd.get("ffmpeg_im_toi_da_giay") or 300))
    except (TypeError, ValueError):
        im = 300
    env["STUDIO_FFMPEG_IM_TOI_DA"] = str(im if im > 0 else 300)
    dr = cd.get("don_rac") if isinstance(cd.get("don_rac"), dict) else {}
    try:
        giu = float(dr.get("giu_cache_ngay", 3))
    except (TypeError, ValueError):
        giu = 3
    env["STUDIO_GIU_CACHE_NGAY"] = str(int(giu) if giu == int(giu) else giu)   # lõi dọn cache dự án theo cùng ngưỡng
    env.update({k: str(v) for k, v in them.items() if v is not None})
    return env


def chay_script(ten, *args, toi_da=120, nhap=None):
    """Chạy một script của skill, trả (mã thoát, chữ in ra). nhap = chuỗi gửi vào stdin."""
    env = env_con()
    r = subprocess.run([py_skill(), os.path.join(SCRIPTS, ten), *args], capture_output=True, cwd=SKILL,
                       env=env, timeout=toi_da, creationflags=KHONG_CUA_SO,
                       input=(nhap.encode("utf-8") if nhap is not None else None))
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace").strip()


def _giet_cay_con(p):
    """giết tiến trình con KÈM cháu (Windows taskkill /T; macOS nhóm tiến trình riêng — chay_script_dong bật với start_new_session)"""
    try:
        if WIN:
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, timeout=30, creationflags=KHONG_CUA_SO)
        else:
            import signal
            os.killpg(p.pid, signal.SIGKILL)
    except Exception as e:
        _nhat_ky(f"không giết được cả cây tiến trình {p.pid}: {type(e).__name__}: {e}")
    with contextlib.suppress(OSError):
        p.kill()


def chay_script_dong(ten, *args, moi_dong=None, cho_im=None, toi_da=None, dung=None, nhap=None, env_them=None):
    """1.2.23 (T2-06): như chay_script nhưng ĐỌC TỪNG DÒNG khi script còn chạy (Popen) — để server đưa tiến độ lên giao diện
    (vd `cap_nhat.py tai` in "TẢI x/y MB · tốc độ · còn ~n phút"), và canh theo ĐỨNG IM thay vì trần tổng:
      moi_dong(dong)   gọi cho mỗi dòng stdout/stderr (đã bỏ \\r\\n; lỗi trong callback chỉ ghi nhật ký, không dừng script)
      cho_im=N         N giây không ra dòng nào → dừng cả cây, mã 124 (None = không canh)
      toi_da=N         trần tổng N giây (None = không trần — script tự canh như cap_nhat.py) → mã 124
      dung             threading.Event: set() → dừng cả cây, mã 130 (người dùng huỷ / Studio tắt)
    → (mã thoát, toàn bộ chữ in ra). 124/130 thì chữ kèm một dòng lý do tiếng Việt ở cuối. Không chạy được → (127, lý do).
    Chữ ký và kết quả của chay_script không đổi."""
    lenh = [py_skill(), os.path.join(SCRIPTS, ten), *args]
    env = env_con(**(env_them or {}))
    kw = {"creationflags": KHONG_CUA_SO} if WIN else {"start_new_session": True}
    try:
        p = subprocess.Popen(lenh, cwd=SKILL, env=env, stdin=subprocess.PIPE if nhap is not None else subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw)
    except OSError as e:
        return 127, f"không chạy được {ten}: {type(e).__name__}: {e}"
    dong_ds, cuoi = [], [time.time()]
    xong_doc = threading.Event()

    def doc():
        try:
            for b in iter(p.stdout.readline, b""):
                d = b.decode("utf-8", "replace").rstrip("\r\n")
                cuoi[0] = time.time()
                dong_ds.append(d)
                if moi_dong:
                    try:
                        moi_dong(d)
                    except Exception as e:
                        _nhat_ky(f"chay_script_dong({ten}): xử lý dòng lỗi {type(e).__name__}: {e}")
        except (OSError, ValueError):
            pass
        finally:
            xong_doc.set()
    threading.Thread(target=doc, daemon=True).start()
    if nhap is not None:
        try:
            p.stdin.write(nhap.encode("utf-8"))
            p.stdin.close()
        except OSError:
            pass
    bat_dau, ly_do, ma = time.time(), "", None
    while True:
        try:
            ma = p.wait(timeout=0.5)
            break
        except subprocess.TimeoutExpired:
            pass
        bay = time.time()
        if dung is not None and dung.is_set():
            ly_do, ma = "đã dừng theo yêu cầu", 130
        elif cho_im and bay - cuoi[0] > cho_im:
            ly_do, ma = f"{ten} không in gì quá {cho_im:g} giây (đứng im) — đã dừng", 124
        elif toi_da and bay - bat_dau > toi_da:
            ly_do, ma = f"{ten} chạy quá {toi_da:g} giây — đã dừng", 124
        else:
            continue
        _giet_cay_con(p)
        with contextlib.suppress(subprocess.TimeoutExpired):
            p.wait(timeout=30)
        break
    if xong_doc.wait(5):                     # cháu còn giữ ống (hiếm) → không chờ vô hạn; luồng đọc đang kẹt thì KHÔNG close (close chờ
        with contextlib.suppress(OSError):   # khoá bộ đệm mà readline đang giữ → treo) — luồng daemon tự tan khi ống đóng
            p.stdout.close()
    else:
        _nhat_ky(f"chay_script_dong({ten}): tiến trình cháu còn giữ đầu ra sau khi {ten} thoát — bỏ đọc phần còn lại")
    chu = "\n".join(dong_ds).strip()
    if ly_do:
        _nhat_ky(f"chay_script_dong: {ly_do}")
        chu = (chu + "\n" if chu else "") + ly_do
    return ma, chu


# ---------------------------------------------------------------- file
# 1.2.23 (T1-06): mất điện / hết pin ngay sau một lần ghi → NTFS/APFS có thể để lại tệp đúng độ dài nhưng toàn byte 0, hoặc
# 0 byte. Ghi: tệp tạm → flush + fsync → giữ bản lành hiện có làm <tệp>.bak → os.replace (+ fsync thư mục trên macOS).
# Đọc: tệp chính hỏng (không phải "không có") → đọc <tệp>.bak, ghi nhật ký; lần ghi sau tự lành tệp chính.
_DA_BAO_HONG = set()


def _nhat_ky(chu):
    """một dòng vào stderr (server.log khi chạy dưới mo.py) — không bao giờ ném"""
    try:
        print(f"[du_lieu {time.strftime('%H:%M:%S')}] {chu}", file=sys.stderr, flush=True)
    except Exception:
        pass


def _doc_json_kq(p):
    """→ (dữ liệu, nguồn): 'chinh' | 'bak' (tệp chính HỎNG nội dung) | 'bak-tam' (tệp chính tạm không mở được) | None.
    Tệp chính KHÔNG CÓ thì không đọc .bak (việc đã xoá không được sống lại).
    1.2.23 (T1-06 vòng 2): tệp chính TẠM không mở được (PermissionError — Windows đang thay tệp, phần mềm diệt virus / sao lưu giữ tệp)
    → thử mở lại tới CHO_MO_LAI giây rồi mới lùi về .bak (bản cũ hơn một lần ghi); lần lùi đó cũng ghi nhật ký. sua_viec KHÔNG ghi
    đè từ nguồn 'bak-tam' (sẽ làm mất tin cuối) — xem _doc_viec_kq / sua_viec."""
    het = None
    while True:
        try:
            with open(p, encoding="utf-8") as f:
                return json.load(f), "chinh"
        except FileNotFoundError:
            return None, None
        except ValueError as e:                         # JSONDecodeError + UnicodeDecodeError: nội dung hỏng (byte 0, cắt dở)
            nguon, loi = "bak", f"hỏng nội dung ({type(e).__name__}: {e})"[:180]
            break
        except OSError as e:                            # PermissionError lúc tệp đang bị thay (Windows)…
            het = het or time.time() + CHO_MO_LAI
            if time.time() < het:
                time.sleep(0.05)
                continue
            nguon, loi = "bak-tam", f"không mở được sau {CHO_MO_LAI:g} s thử lại ({type(e).__name__}: {e})"[:200]
            break
    try:
        with open(p + ".bak", encoding="utf-8") as f:
            o = json.load(f)
    except (OSError, ValueError):
        o = None
    try:
        st = os.stat(p); dau = (p, nguon, st.st_mtime, st.st_size)
    except OSError:
        dau = (p, nguon, 0, 0)
    if dau not in _DA_BAO_HONG:                         # mỗi trạng thái tệp hỏng chỉ ghi một dòng (UI hỏi mỗi 1,2 s)
        _DA_BAO_HONG.add(dau)
        _nhat_ky(f"tệp {p} {loi} → " + (("đã đọc bản lưu .bak" + (" (có thể thiếu lần ghi cuối)" if nguon == "bak-tam" else ""))
                                       if o is not None else "KHÔNG có bản lưu .bak dùng được"))
    return (o, nguon) if o is not None else (None, None)


CHO_MO_LAI = 1.0          # giây thử mở lại tệp đang bị khoá tạm trước khi lùi về .bak (T1-06 vòng 2)


def doc_json(p, mac_dinh=None):
    o, nguon = _doc_json_kq(p)
    return mac_dinh if nguon is None else o


def _tep_lanh(p, la_json=True):
    """kiểm rẻ (không parse): tệp có, khác rỗng, đầu và cuối không có byte 0 (dấu hiệu mất điện); JSON thì còn phải mở bằng
    { / [ và đóng bằng } / ] (tệp bị cắt dở không lọt) — đáng giữ làm .bak"""
    try:
        n = os.path.getsize(p)
        if n <= 0:
            return False
        with open(p, "rb") as f:
            dau = f.read(64)
            f.seek(max(0, n - 64))
            cuoi = f.read(64)
        if b"\x00" in dau or b"\x00" in cuoi:
            return False
        if la_json:
            a, b = dau.lstrip(b"\xef\xbb\xbf \t\r\n")[:1], cuoi.rstrip(b" \t\r\n")[-1:]
            return (a, b) in ((b"{", b"}"), (b"[", b"]"))
        return True
    except OSError:
        return False


def _giu_bak(p, la_json=True):
    """bản hiện tại (lành) → <p>.bak trước khi bị thay. Liên kết cứng (không chép, gần như không tốn); ổ không hỗ trợ
    liên kết cứng (FAT/exFAT) thì chép nếu ≤ 4 MB. Không giữ được thì chỉ ghi nhật ký — không chặn lần ghi chính."""
    if not _tep_lanh(p, la_json):
        return
    bak, tam = p + ".bak", f"{p}.{os.getpid()}.{threading.get_ident()}.bak-tam"
    try:
        with contextlib.suppress(FileNotFoundError):
            os.remove(tam)
        try:
            os.link(p, tam)
        except OSError:
            if os.path.getsize(p) > 4 * 1024 * 1024:
                return
            import shutil
            shutil.copyfile(p, tam)
        os.replace(tam, bak)
    except OSError as e:
        _nhat_ky(f"không giữ được bản lưu {bak}: {e}")
        with contextlib.suppress(OSError):
            os.remove(tam)


def _ghi_nguyen_tu(p, viet, giu_bak=True, la_json=True):
    """viet(f) ghi nội dung vào tệp tạm; flush + fsync rồi mới thay tệp chính (giữ .bak). Lỗi → xoá tệp tạm và NÉM lên."""
    d = os.path.dirname(p)
    if d:
        os.makedirs(d, exist_ok=True)
    tam = f"{p}.{os.getpid()}.{threading.get_ident()}.tmp"       # có mã luồng: hai luồng cùng ghi một tệp không giẫm tệp tạm
    try:
        with open(tam, "w", encoding="utf-8") as f:
            viet(f)
            f.flush()
            os.fsync(f.fileno())
        if giu_bak:
            _giu_bak(p, la_json)
        for _ in range(40):
            try:
                os.replace(tam, p)
                break
            except PermissionError:                 # Windows: tệp đang được tiến trình khác mở đọc
                time.sleep(0.05)
        else:
            os.replace(tam, p)
    except BaseException:
        with contextlib.suppress(OSError):
            os.remove(tam)
        raise
    if not WIN and d:                               # macOS: đổi tên chỉ bền khi thư mục cũng được fsync
        try:
            fd = os.open(d, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        except OSError:
            pass


def ghi_json(p, o, giu_bak=True):
    """ghi nguyên tử + bền (fsync). giu_bak: giữ bản lành hiện có làm <p>.bak (1.2.23 T1-06)"""
    _ghi_nguyen_tu(p, lambda f: json.dump(o, f, ensure_ascii=False, indent=2), giu_bak=giu_bak)


def ghi_chu(p, s):
    """1.2.23 (T1-06): ghi văn bản nguyên tử (phong-cach.md, anh-bia.md…) — cùng cách với ghi_json"""
    _ghi_nguyen_tu(p, lambda f: f.write(s), la_json=False)


def xoa_kem_bak(p):
    """xoá tệp + bản lưu .bak của nó (xoá việc / bài học: bản lưu không được làm nó sống lại). Tệp chính không có → FileNotFoundError"""
    os.remove(p)
    with contextlib.suppress(OSError):
        os.remove(p + ".bak")


def doc_chu(p, mac_dinh=""):
    try:
        with open(p, encoding="utf-8") as f:
            return f.read()
    except (OSError, ValueError):                   # 1.2.23: tệp sai mã UTF-8 (hỏng / sửa tay bằng ANSI) không làm nổ người gọi
        return mac_dinh


@contextlib.contextmanager
def khoa(toi_da=60):
    """khoá tệp dùng chung cho viec/*.json (server + bao.py). 1.2.21: KHÔNG bỏ khoá sau 5 s nữa — chờ tới 60 s rồi lỗi rõ
    (bản cũ hai bên cùng ghi viec.json). Khoá bỏ quên > 10 s (tiến trình chết) thì tự gỡ."""
    han = time.time() + toi_da
    fd = None
    while True:
        try:
            fd = os.open(KHOA, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            with contextlib.suppress(OSError):
                if time.time() - os.path.getmtime(KHOA) > 10:
                    os.remove(KHOA)
                    continue
            if time.time() > han:
                raise RuntimeError(f"không lấy được khoá dữ liệu Studio sau {toi_da} s ({KHOA}) — tiến trình khác đang giữ")
            time.sleep(0.02)
    _GIU_KHOA.n = getattr(_GIU_KHOA, "n", 0) + 1         # 1.2.23: luồng này đang giữ khoá (doc_viec biết để không xin lại)
    try:
        yield
    finally:
        _GIU_KHOA.n -= 1
        if fd is not None:
            os.close(fd)
            with contextlib.suppress(OSError):
                os.remove(KHOA)


_GIU_KHOA = threading.local()


def khong_dau(s):
    s = unicodedata.normalize("NFD", (s or "").replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def slug(s, toi_da=40):
    return re.sub(r"[^a-z0-9]+", "-", khong_dau(s).lower()).strip("-")[:toi_da] or "ho-so"


# ---------------------------------------------------------------- hồ sơ (tầng cá nhân của não)
def ho_so_dang_dung():
    return doc_chu(os.path.join(CN, "HIEN-TAI")).strip()


def ds_ho_so():
    kq = []
    if not os.path.isdir(CN):
        return kq
    for ten in sorted(os.listdir(CN)):
        d = os.path.join(CN, ten)
        if ten.startswith(("_", ".")) or not os.path.isdir(d):
            continue
        c = doc_json(os.path.join(d, "cau-hinh.json"), {})
        c = c if isinstance(c, dict) else {}                     # 1.2.23: cau-hinh.json lệch dạng không làm gãy cả danh sách
        pc = c.get("phong_cach") if isinstance(c.get("phong_cach"), dict) else {}
        bo3 = pc.get("bo_3_mau") if isinstance(pc.get("bo_3_mau"), list) else []
        m = (c.get("mau") if isinstance(c.get("mau"), dict) else {}).get("nhan") or (bo3[2] if len(bo3) > 2 else "")
        # 1.2.23 (A-21): không còn "#FFD200" làm màu mặc định — hồ sơ chưa chọn màu trả "" (giao diện hiện trung tính;
        # màu này từng bị tab Thương hiệu điền sẵn rồi lưu thành mau.nhan → vào video dù khách không chọn)
        kq.append({"ten": ten, "kenh": (c.get("kenh") if isinstance(c.get("kenh"), dict) else {}).get("ten") or ten,
                   "mau": m if isinstance(m, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", m) else "",
                   "bo": c.get("_tu_bo") or "", "tao_luc": os.path.getctime(d)})
    return kq


def bo_phong_cach():
    """1.2.23 (C-27/C-26, quyết định anh 14/11): GỠ ba bộ phong cách mẫu của người bán (soi-dong/bien-tap/neon — font, màu, nhịp,
    mức nhạc của người bán trộn thẳng vào hồ sơ khách; Studio trắng). Hồ sơ mới luôn tạo TRỐNG rồi học từ video / kênh của chính
    khách. Giữ hàm (trả danh sách rỗng) để server / giao diện bản cũ gọi không nổ."""
    return []


_KHOA_TAO_HO_SO = threading.Lock()          # hai lần bấm "Tạo hồ sơ" cùng tên: lần sau không được dọn mất hồ sơ lần trước vừa tạo


def tao_ho_so(ten_kenh, mau, bo=None, ma=None, gu=None):
    """tạo hồ sơ kênh TRỐNG (nao.py ho-so tao). `bo` giữ trong chữ ký cho bên gọi cũ nhưng BỎ QUA (C-27: không còn bộ phong cách
    mẫu). 1.2.23 (C-26): tạo hỏng giữa chừng → dọn thư mục hồ sơ dở (trước để lại → tạo lại báo "đã có hồ sơ")."""
    ma = slug(ma or ten_kenh)
    with _KHOA_TAO_HO_SO:
        d = os.path.join(CN, ma)
        if os.path.exists(d):
            raise ValueError(f"đã có hồ sơ “{ma}”")
        try:
            rc, out = chay_script("nao.py", "ho-so", "tao", ma)
            if rc or not os.path.isdir(d):
                raise RuntimeError((out or "").strip()[-600:] or f"không tạo được hồ sơ (mã {rc})")
            _dien_ho_so(ma, ten_kenh, mau, gu)
        except BaseException:
            _don_ho_so_do(d)
            raise
    return ma


def _don_ho_so_do(d):
    """xoá thư mục hồ sơ tạo dở (chỉ trong nao/ca-nhan, không bao giờ _mau)"""
    import shutil
    try:
        if os.path.basename(d).startswith("_") or os.path.dirname(os.path.abspath(d)) != os.path.abspath(CN):
            return
        if os.path.isdir(d):
            shutil.rmtree(d)
    except OSError as e:
        _nhat_ky(f"không dọn được hồ sơ tạo dở {d}: {type(e).__name__}: {e} — xoá tay thư mục này rồi tạo lại")


def _dien_ho_so(ma, ten_kenh, mau, gu):
    p = os.path.join(CN, ma, "cau-hinh.json")
    c = doc_json(p, {})
    c.setdefault("kenh", {})["ten"] = ten_kenh
    if re.fullmatch(r"#[0-9A-Fa-f]{6}", mau or ""):
        c.setdefault("mau", {})["nhan"] = mau.upper()
        # 1.2.23 (A-21): chỉ ghi ĐÚNG màu khách chọn. Không tự dựng bo_3_mau ["#FFFFFF", "#101012", màu] — cặp sáng/tối đó là
        # của máy, khách chưa từng chọn. Màu sáng/tối để kênh / AI quyết. Bảng 3 màu có sẵn (khách tự điền) thì chỉ đồng bộ ô nhấn.
        pc = c.get("phong_cach") if isinstance(c.get("phong_cach"), dict) else {}
        bo3 = pc.get("bo_3_mau")
        if isinstance(bo3, list) and len(bo3) >= 3:
            bo3 = list(bo3)
            bo3[2] = mau.upper()
            pc["bo_3_mau"] = bo3
    gu = {k: str(v or "").strip()[:300] for k, v in (gu or {}).items()}
    if any(gu.values()):
        c["gu_tao"] = {k: v for k, v in gu.items() if v}          # 1.4.2 (4.7): điều khách khai lúc tạo kênh — Đạo diễn điền sẵn vào Nạp nhanh
    if gu.get("cam_giac"):
        c.setdefault("phong_cach", {})["cam_giac"] = gu["cam_giac"]
    ghi_json(p, c)
    if any(gu.values()):                                   # 1.2.19 (D4): gu người dùng ghi lúc tạo → phong-cach.md (AI đọc ở "Gu người dùng ghi")
        try:
            pm = os.path.join(CN, ma, "phong-cach.md")
            s = doc_chu(pm) or "# Phong cách riêng\n\n## Thích\n-\n## Cấm\n-\n"
            them = []
            if gu.get("ve"):
                them.append(f"- Kênh nói về: {gu['ve']}")
            if gu.get("cam_giac"):
                them.append(f"- Muốn người xem cảm thấy: {gu['cam_giac']}")
            if them:
                s = s.replace("## Thích\n-\n", "## Thích\n" + "\n".join(them) + "\n", 1) if "## Thích\n-\n" in s else s + "\n## Thích\n" + "\n".join(them) + "\n"
            if gu.get("cam"):
                s = s.replace("## Cấm\n-\n", f"## Cấm\n- {gu['cam']}\n", 1) if "## Cấm\n-\n" in s else s + f"\n## Cấm\n- {gu['cam']}\n"
            if gu.get("link"):
                s += f"\n## Kênh / video tham khảo (học ở thẻ Học từ video)\n- {gu['link']}\n"
            ghi_chu(pm, s)                                 # 1.2.23 (T1-06): ghi nguyên tử
        except Exception as e:                             # hồ sơ đã tạo xong — không làm hỏng cả lần tạo, nhưng không im lặng
            _nhat_ky(f"hồ sơ {ma}: không ghi được gu vào phong-cach.md ({type(e).__name__}: {e})")


def chi_tiet_ho_so(ten):
    d = os.path.join(CN, ten)
    if not os.path.isdir(d) or ten.startswith("_"):
        raise KeyError(ten)
    c = doc_json(os.path.join(d, "cau-hinh.json"), {})
    gop_y = []
    for ln in doc_chu(os.path.join(d, "gop-y.md")).splitlines():
        if ln.startswith("| ") and not ln.startswith(("| Ngày", "|---")):
            o = [x.strip() for x in ln.strip().strip("|").split("|")]
            if any(o):
                gop_y.append((o + ["", "", "", ""])[:4])
    return {"ten": ten, "cau_hinh": c, "phong_cach": doc_chu(os.path.join(d, "phong-cach.md")),
            "anh_bia": doc_chu(os.path.join(d, "anh-bia.md")), "gop_y": gop_y,
            "nguon_hoc": doc_json(os.path.join(d, "nguon-hoc.json"), []),
            "lich_su": lich_su(ten), "bai_hoc": bai_hoc(ten), "dang_dung": ho_so_dang_dung() == ten,
            "thu_vien_hoc": thu_vien_hoc(ten)}


def thu_vien_hoc(ten):
    """1.2.15: THƯ VIỆN HỌC của hồ sơ (nao/ca-nhan/<hs>/hoc/*.json — bộ học tách khung → AI phân tích → hành động máy dựng lại được)"""
    d = os.path.join(CN, ten, "hoc")
    ra = []
    for f in sorted(glob.glob(os.path.join(d, "*.json")), key=os.path.getmtime, reverse=True):
        c = doc_json(f, {}) or {}
        if not c:
            continue
        ma = os.path.splitext(os.path.basename(f))[0]
        ra.append({"id": ma, "ten": c.get("ten") or ma, "nguon": c.get("nguon") or c.get("kenh_mau", ""), "luc": c.get("luc", ""),
                   "da_hoc": c.get("da_hoc") or [], "hanh_dong": c.get("hanh_dong_tom_tat") or [], "cau_truc": c.get("cau_truc") or [],
                   "hop": c.get("hop_noi_dung") or [], "can": c.get("can_tu_lieu") or [], "thieu": c.get("thieu") or [],
                   "bat": c.get("bat", True), "anh": bool(c.get("anh")) and os.path.exists(os.path.join(d, ma + ".jpg"))})
    return ra


def sua_bai_hoc(ten, ma, bat=None, xoa=False):
    """bật/tắt (AI có thấy bài này khi dựng video của hồ sơ không) hoặc xoá một bài trong thư viện học"""
    if not re.fullmatch(r"[\w.-]+", ma):
        raise ValueError("mã bài không hợp lệ")
    d = os.path.join(CN, ten, "hoc")
    p = os.path.join(d, ma + ".json")
    if not os.path.exists(p):
        raise KeyError(ma)
    if xoa:
        for f in (p, os.path.join(d, ma + ".jpg")):
            if os.path.exists(f):
                xoa_kem_bak(f)
        return
    c = doc_json(p)
    if not isinstance(c, dict):                   # 1.2.23 (T1-06): bài hỏng không còn bị ghi đè thành {"bat": …} (mất cả bài)
        raise ValueError(f"bài học “{ma}” bị hỏng (không đọc được nội dung) — không sửa để khỏi mất bài; xoá rồi học lại")
    c["bat"] = bool(bat)
    mt = os.path.getmtime(p)
    ghi_json(p, c)                                # 1.2.23 (T1-06): ghi nguyên tử (bản cũ ghi thẳng 'w')
    try:
        os.utime(p, (mt, mt))                     # 1.2.20: bật/tắt không làm bài cũ thành "mới nhất" (máy dựng chọn bài theo mtime)
    except OSError:
        pass


def _tron(cu, moi):
    if not isinstance(cu, dict) or not isinstance(moi, dict):
        return moi
    kq = dict(cu)
    for k, v in moi.items():
        if k.startswith("_"):
            continue
        kq[k] = _tron(cu.get(k), v)
    return kq


def sua_ho_so(ten, cau_hinh=None, phong_cach=None, anh_bia=None, nguon_hoc=None):
    d = os.path.join(CN, ten)
    if not os.path.isdir(d) or ten.startswith("_"):
        raise KeyError(ten)
    if cau_hinh is not None:
        p = os.path.join(d, "cau-hinh.json")
        ghi_json(p, _tron(doc_json(p, {}), cau_hinh))
    for ten_file, nd in (("phong-cach.md", phong_cach), ("anh-bia.md", anh_bia)):
        if nd is not None:
            ghi_chu(os.path.join(d, ten_file), nd)          # 1.2.23 (T1-06): ghi nguyên tử
    if nguon_hoc is not None:
        ghi_json(os.path.join(d, "nguon-hoc.json"), nguon_hoc)


def _video_bo_nao(ten):
    """1.4.2 (L01-7): từ lõi 1.3/v4 việc giao ghi vào SỔ VIDEO của bộ não kênh (v4/nao), không còn .phieu-cu → đọc sổ đó.
    Mới trước. Bộ não hỏng / chưa có → []."""
    try:
        for _p in (os.path.join(SKILL, "v4", "nao"),):
            if _p not in sys.path:
                sys.path.insert(0, _p)
        import bo_nao as _BN
        ds = _BN.ds_the_video(ten) if _BN.co(ten) else []
    except Exception:
        return []
    kq = []
    for v in reversed(ds):
        if not isinstance(v, dict):
            continue
        luc = v.get("luc_giao") or v.get("tao_luc")
        gy = [str(g.get("noi_dung") or g.get("tom_tat") or "") for g in (v.get("gop_y") or []) if isinstance(g, dict)]
        kq.append({"ten": os.path.basename(str(v.get("du_an") or "")) or str(v.get("ma") or ""), "loai": "dung",
                   "mo_luc": time.strftime("%Y-%m-%d %H:%M", time.localtime(luc)) if isinstance(luc, (int, float)) else "",
                   "giao": os.path.dirname(str(v.get("video") or "")) if v.get("video") else "",
                   "gop_y": " · ".join(x for x in gy if x)[:300], "so_buoc": 0, "nguon": "bo_nao"})
    return kq


def lich_su(ten):
    """Việc đã giao của hồ sơ: sổ video của bộ não kênh (1.3+) + phiếu cũ .phieu-cu/ (≤ 1.2.x). Mới trước."""
    d = os.path.join(SKILL, ".phieu-cu")
    kq = _video_bo_nao(ten)
    if os.path.isdir(d):
        for f in sorted(os.listdir(d), reverse=True):
            p = doc_json(os.path.join(d, f), {})
            if p.get("ho_so") == ten:
                kq.append({"ten": p.get("ten"), "loai": p.get("loai"), "mo_luc": p.get("mo_luc"),
                           "giao": (p.get("buoc", {}).get("11") or {}).get("dau_ra", ""),
                           "gop_y": (p.get("buoc", {}).get("12") or {}).get("dau_ra", ""),
                           "so_buoc": len(p.get("buoc", {}))})
    return kq[:500]


def _dau(p):
    s = doc_chu(p)
    m = re.match(r"---\r?\n(.*?)\r?\n---", s, re.S)
    d = {}
    if m:
        for ln in m.group(1).splitlines():
            if ":" in ln:
                k, v = ln.split(":", 1)
                d[k.strip()] = v.strip()
    tieu = re.search(r"^# (.+)$", s, re.M)
    d["_tieu"] = tieu.group(1).strip() if tieu else ""
    return d


def bai_hoc(ho_so=None):
    """Bài học trong tầng kiến thức. ho_so → chỉ bài học được học cho hồ sơ đó (khoá `ho_so:` ở phần đầu)."""
    kq = []
    for lop in ("cua-toi", "nguoi-ban"):
        d = os.path.join(KT, lop)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d), reverse=True):
            if not f.endswith(".md") or not f[:1].isdigit():
                continue
            m = _dau(os.path.join(d, f))
            if ho_so and m.get("ho_so") != ho_so:
                continue
            kq.append({"file": f"{lop}/{f}", "lop": lop, "tieu": m["_tieu"], "nguon": m.get("nguon", ""),
                       "ngay": m.get("ngay", ""), "the": m.get("the", ""), "tin_cay": m.get("do_tin_cay", "")})
    return kq


# ---------------------------------------------------------------- phiếu quy trình (chỉ đọc)
PHIEU_VIEC = os.path.join(DATA, "phieu")      # mỗi việc trên Studio một phiếu riêng (QUY_TRINH_PHIEU)


def p_phieu(vid):
    return os.path.join(PHIEU_VIEC, f"{vid}.json")


def phieu(vid=None):
    """Phiếu của việc đang xem; việc chưa mở phiếu → phiếu chung (khi người dùng làm qua chat)."""
    if vid and re.fullmatch(r"[a-z0-9-]{4,60}", vid):
        p = doc_json(p_phieu(vid))
        if p:
            return p
        # việc tạo trước khi có phiếu riêng: dùng phiếu chung nếu cùng hồ sơ và mở sau khi việc bắt đầu
        v = doc_json(_p_viec(vid))
        g = doc_json(os.path.join(SKILL, ".phieu-hien-tai.json"))
        if v and g and g.get("ho_so") == v.get("ho_so"):
            try:
                mo = time.mktime(time.strptime(g.get("mo_luc", ""), "%Y-%m-%d %H:%M"))
            except ValueError:
                mo = 0
            if mo >= v.get("tao_luc", 0) - 60:
                return g
        return None
    return doc_json(os.path.join(SKILL, ".phieu-hien-tai.json"))


def ds_phieu(vid):
    """Mọi phiếu của một việc (một việc có thể dựng nhiều video — mỗi video một phiếu): phiếu đã giao trong
    .phieu-cu có `viec` = vid, cộng phiếu đang mở của việc. Cũ trước, mới sau."""
    if not vid or not re.fullmatch(r"[a-z0-9-]{4,60}", vid):
        return []
    kq = {}
    d = os.path.join(SKILL, ".phieu-cu")
    if os.path.isdir(d):
        for f in os.listdir(d):
            p = doc_json(os.path.join(d, f))
            if p and p.get("viec") == vid:
                kq[(p.get("ten"), p.get("mo_luc"))] = p
    hien = phieu(vid)
    if hien:
        kq[(hien.get("ten"), hien.get("mo_luc"))] = hien      # bản đang mở mới hơn bản lưu (có thể đã thêm bước 12)
    return sorted(kq.values(), key=lambda p: p.get("mo_luc", ""))


def luu_tru_ho_so(ten):
    """Cất hồ sơ khỏi danh sách (không xoá): chuyển vào nao/ca-nhan/.luu-tru/ — lấy lại được bằng tay."""
    d = os.path.join(CN, ten)
    if not os.path.isdir(d) or ten.startswith(("_", ".")):
        raise KeyError(ten)
    dich = os.path.join(CN, ".luu-tru", f"{ten}-{time.strftime('%Y%m%d-%H%M%S')}")
    os.makedirs(os.path.dirname(dich), exist_ok=True)
    os.replace(d, dich)
    if ho_so_dang_dung() == ten:
        with contextlib.suppress(OSError):
            os.remove(os.path.join(CN, "HIEN-TAI"))
    for v in ds_viec(ten):
        with contextlib.suppress(OSError):
            os.replace(_p_viec(v["id"]), _p_viec(v["id"]) + ".luu-tru")
        with contextlib.suppress(OSError):              # 1.2.23 (T1-06): bản lưu .bak đi theo việc
            os.replace(_p_viec(v["id"]) + ".bak", _p_viec(v["id"]) + ".luu-tru.bak")
    return dich


def xoa_ho_so(ten):
    """1.2.15: XOÁ HẲN hồ sơ (gu, thương hiệu, thư viện học, góp ý) + các đoạn chat của nó. Video đã giao và thư mục dự án GIỮ NGUYÊN."""
    d = os.path.join(CN, ten)
    if not os.path.isdir(d) or ten.startswith(("_", ".")) or not re.fullmatch(r"[\w-]+", ten):
        raise KeyError(ten)
    import shutil as _sh
    for v in ds_viec(ten):
        with contextlib.suppress(OSError):
            xoa_kem_bak(_p_viec(v["id"]))
    _sh.rmtree(d)
    if ho_so_dang_dung() == ten:
        with contextlib.suppress(OSError):
            os.remove(os.path.join(CN, "HIEN-TAI"))
    return True


def ten_buoc():
    try:
        sys.path.insert(0, SCRIPTS)
        import quy_trinh
        return {str(k): v for k, v in quy_trinh.BUOC.items()}
    except Exception:
        return {}


# ---------------------------------------------------------------- Studio 2.0: phiếu 30 bước + phong cách nhanh
V2 = os.path.join(SKILL, "v2")
PHIEU2 = os.path.join(DATA, "phieu2")


def p_phieu2(vid):
    """con trỏ phiếu 2.0 của một việc (file chứa thư mục dự án đang mở) — truyền cho Claude qua QUY_TRINH_PHIEU2"""
    os.makedirs(PHIEU2, exist_ok=True)
    return os.path.join(PHIEU2, f"{vid}.txt")


def buoc2():
    try:
        if V2 not in sys.path:
            sys.path.insert(0, V2)
        import buoc
        return {"buoc": [{"id": b[0], "gd": b[1], "ten": b[2], "ai": b[3], "ra": b[4]} for b in buoc.BUOC],
                "giai_doan": buoc.GIAI_DOAN, "cong": {str(k): {"sau": v[0], "ten": v[1], "ngan": getattr(buoc, "CONG_NGAN", {}).get(k, "")} for k, v in buoc.CONG.items()},
                "phan": [{"ten": t, "mo_ta": m, "buoc": ds} for t, m, ds in getattr(buoc, "PHAN", [])]}
    except Exception as e:
        return {"loi": str(e)}


def ds_phieu2(vid):
    """mọi phiếu 2.0 của việc (mỗi video một dự án), cũ trước mới sau"""
    if not vid or not re.fullmatch(r"[a-z0-9-]{4,60}", vid):
        return []
    p = os.path.join(PHIEU2, f"{vid}.txt.ds")
    try:
        ds = [l.strip() for l in open(p, encoding="utf-8") if l.strip()]
    except OSError:
        return []
    kq, da = [], set()
    for d in ds:
        if d in da:
            continue
        da.add(d)
        ph = doc_json(os.path.join(d, "phieu.json"))
        if ph:
            kh = os.path.join(d, "ke-hoach.png")
            ph["_ke_hoach_png"] = kh if os.path.exists(kh) else None
            ph["_may"] = (doc_json(os.path.join(d, "doc", "nguon.json")) or {}).get("may") or None   # 1.2.21: lựa chọn máy (A1 ghi) → tổng quan việc
            try:
                ph["_eta"] = uoc_thoi_gian(d, ph)
            except Exception:
                ph["_eta"] = None
            kq.append(ph)
    return kq


# ---------------------------------------------------------------- 1.3: thời gian 3 phần + ước lượng còn lại (học từ máy này)
P_THOI_GIAN = os.path.join(DATA, "thoi-gian.json")
_MAC_DINH = {"doc": 1.6, "tu_duy": 420.0, "dung": 3.2}     # đọc, dựng: giây máy / giây video · tư duy: giây (AI nghĩ)
_MOC = {"doc": ("0.1", "2.1"), "tu_duy": ("2.1", "3.6"), "dung": ("3.6", "7.2")}


def _luc(ph, b):
    x = (ph.get("buoc") or {}).get(b) or {}
    try:
        return time.mktime(time.strptime(x.get("luc", "")[:19], "%Y-%m-%d %H:%M:%S"))
    except (ValueError, TypeError):
        return None


def _dai_video(d):
    for f, k in (("23-kich-ban.json", "dur"), ("23-kich-ban.nhap.json", "dur")):
        v = (doc_json(os.path.join(d, f)) or {}).get(k)
        if v:
            return float(v)
    t = ((doc_json(os.path.join(d, "14-nguyen-lieu.json")) or {}).get("tom_tat") or {}).get("tong_giay")
    if t:
        return float(t)
    return 60.0


def _dai_nguon(d):
    """tổng giây video THÔ khách thả vào — bước Đọc tốn thời gian theo con số này (24 clip ≠ 1 clip)"""
    t = ((doc_json(os.path.join(d, "14-nguyen-lieu.json")) or {}).get("tom_tat") or {}).get("tong_giay")
    return float(t) if t else _dai_video(d)


def _dai_ra(d):
    """giây video THÀNH PHẨM — bước Dựng tốn thời gian theo con số này (đầu ra 30 s thì dựng 30 s, dù thô dài 40 phút)"""
    for f in ("23-kich-ban.json", "23-kich-ban.nhap.json"):
        v = (doc_json(os.path.join(d, f)) or {}).get("dur")
        if v:
            return float(v)
    return min(_dai_nguon(d), 60.0)


def _hoc(d, ph, tg):
    """phiếu đã đóng → cập nhật tốc độ thật của máy này (trung bình trượt), mỗi dự án học một lần"""
    if d in tg.setdefault("da_hoc", []):
        return False
    # 1.2.13: Đọc chia theo giây THÔ, Dựng chia theo giây THÀNH PHẨM (bản cũ chia cả hai theo thành phẩm rồi nhân với
    # giây thô → 24 clip ra "còn 963 phút"). Tốc độ Đọc học theo khoá mới "doc_n"; khoá "doc" cũ bị bỏ vì đo sai đơn vị.
    dai = {"doc": _dai_nguon(d), "dung": _dai_ra(d)}
    for k, (a, b) in _MOC.items():
        ta, tb = _luc(ph, a), _luc(ph, b)
        if ta and tb and tb > ta:
            v = (tb - ta) if k == "tu_duy" else (tb - ta) / max(10.0, dai[k])
            # 1.2.13: phiếu mở lâu (chờ khách góp ý, sửa nhiều vòng, máy tắt qua đêm) KHÔNG phải tốc độ máy/AI → bỏ, không học
            if (k == "tu_duy" and v > 3600) or (k != "tu_duy" and v > 40):
                continue
            kk = "doc_n" if k == "doc" else k
            cu = tg.get(kk, _MAC_DINH[k])
            tg[kk] = round(cu * 0.6 + v * 0.4, 3)
    tg["da_hoc"] = (tg["da_hoc"] + [d])[-40:]
    return True


def uoc_thoi_gian(d, ph):
    """→ {phan: 0|1|2|3, con_lai: giây ước tính còn lại cả việc, con_phan: giây còn của phần hiện tại, da: giây đã chạy}"""
    if V2 not in sys.path:
        sys.path.insert(0, V2)
    import buoc as _B
    tg = doc_json(P_THOI_GIAN) or {}
    if ph.get("dong"):
        if _hoc(d, ph, tg):
            try:
                ghi_json(P_THOI_GIAN, tg)                 # 1.2.23 (T1-06): ghi nguyên tử (bản cũ ghi thẳng 'w')
            except OSError as e:
                _nhat_ky(f"không ghi được {P_THOI_GIAN}: {e}")
        return {"phan": 3, "con_lai": 0, "con_phan": 0}
    du = {"doc": min(tg.get("doc_n", _MAC_DINH["doc"]), 6.0) * _dai_nguon(d), "tu_duy": min(tg.get("tu_duy", _MAC_DINH["tu_duy"]), 1800.0),   # 1.2.13: trần 30 phút
          "dung": min(tg.get("dung", _MAC_DINH["dung"]), 30.0) * _dai_ra(d)}
    xong = ph.get("buoc") or {}
    phan = next((i for i, (_, _, ds) in enumerate(_B.PHAN) if not all(b in xong for b in ds)), 3)
    khoa = ["doc", "tu_duy", "dung"]
    if phan >= 3:
        return {"phan": 3, "con_lai": 0, "con_phan": 0}
    bat = _luc(ph, _MOC[khoa[phan]][0]) or _luc(ph, "0.1") or time.time()
    da = max(0.0, time.time() - bat)
    con_phan = max(30.0, du[khoa[phan]] - da)
    con = con_phan + sum(du[k] for k in khoa[phan + 1:])
    return {"phan": phan, "con_lai": round(con), "con_phan": round(con_phan), "da": round(da)}


def phong_cach_nhanh():
    """1.3: 20 phong cách nhanh của lõi mới (v3/phong_cach — mỗi gói là một Style Spec)"""
    out = []
    thu = os.path.join(SKILL, "v3", "phong_cach")
    for f in sorted(glob.glob(os.path.join(thu, "*.json"))):
        g = doc_json(f)
        if not g or not g.get("spec"):
            continue
        anh = os.path.join(thu, g.get("minh_hoa") or f"minh-hoa/{g.get('id')}.jpg")
        pal = (g.get("spec") or {}).get("palette") or {}
        out.append({"id": g.get("id"), "ten": g.get("ten"), "lenh": g.get("lenh", []), "mo_ta": g.get("mo_ta", ""),
                    "hop_voi": g.get("hop_voi", []), "grade": g.get("grade"), "anh": anh if os.path.exists(anh) else None,
                    "mau": {k: pal.get(k) for k in ("nhan", "sang", "toi") if pal.get(k)}})
    return out


# ---------------------------------------------------------------- việc + trò chuyện (dữ liệu riêng của Studio)
def _p_viec(vid):
    if not re.fullmatch(r"[a-z0-9-]{4,60}", vid or ""):
        raise KeyError(vid)
    return os.path.join(VIEC, vid + ".json")


def tao_viec(ho_so, ten="Việc mới", loai="dung"):
    vid = time.strftime("%Y%m%d-%H%M%S-") + os.urandom(2).hex()
    v = {"id": vid, "ho_so": ho_so, "ten": ten, "loai": loai, "tao_luc": time.time(),
         "cap_nhat": time.time(), "phien": None, "tin": []}
    with khoa():
        ghi_json(_p_viec(vid), v)
    return v


TIN_KHOI_PHUC = ("Đã khôi phục đoạn chat này từ bản lưu gần nhất — tệp chính bị hỏng (thường do máy tắt đột ngột / mất điện). "
                 "Tin nhắn cuối cùng trước lúc đó có thể thiếu.")


def doc_viec(vid):
    """1.2.23 (T1-06): tệp việc hỏng (mất điện) → đọc bản lưu .bak, thêm một dòng hệ thống báo đã khôi phục, và tự lành tệp
    chính (khi luồng này chưa giữ khoá; đang giữ — trong sua_viec — thì lần ghi của sua_viec lành luôn)."""
    return _doc_viec_kq(vid)[0]


def _doc_viec_kq(vid):
    """→ (việc, nguồn) — nguồn như _doc_json_kq ('chinh' | 'bak' | 'bak-tam')"""
    p = _p_viec(vid)
    v, nguon = _doc_json_kq(p)
    if not isinstance(v, dict) or not isinstance(v.get("tin"), list):
        if nguon is not None:
            _nhat_ky(f"việc {vid}: tệp không đúng dạng việc (thiếu danh sách tin) — bỏ qua")
        raise KeyError(vid)
    if nguon == "bak":
        cuoi = v["tin"][-1] if v["tin"] else {}
        if not (cuoi.get("vai") == "he_thong" and cuoi.get("noi_dung") == TIN_KHOI_PHUC):
            v["tin"].append({"vai": "he_thong", "noi_dung": TIN_KHOI_PHUC, "luc": time.time()})
        if not getattr(_GIU_KHOA, "n", 0):
            try:
                with khoa(toi_da=5):
                    if _doc_json_kq(p)[1] == "bak":       # chưa ai lành trong lúc chờ khoá
                        ghi_json(p, v, giu_bak=False)        # .bak đang là bản lành duy nhất — không đè bằng tệp hỏng
                        _nhat_ky(f"việc {vid}: đã ghi lại tệp chính từ bản lưu")
            except (OSError, RuntimeError) as e:
                _nhat_ky(f"việc {vid}: chưa ghi lại được tệp chính từ bản lưu ({e}) — lần ghi sau sẽ lành")
    return v, nguon


CHO_VIEC_BI_KHOA = 8.0    # giây sua_viec chờ tệp việc hết bị khoá (T1-06 vòng 2) trước khi báo lỗi thay vì ghi đè từ .bak cũ


def sua_viec(vid, fn):
    """đọc → fn(v) → ghi, dưới khoá. 1.2.23 (T1-06 vòng 2): tệp việc đang bị phần mềm khác KHOÁ (đọc được .bak cũ hơn một lần ghi)
    → không ghi đè từ bản đó (mất tin cuối, im lặng): thử đọc lại tới CHO_VIEC_BI_KHOA giây, vẫn khoá thì ném OSError rõ — như lần
    ghi sẽ hỏng vì cùng khoá đó."""
    with khoa():
        het = time.time() + CHO_VIEC_BI_KHOA
        while True:
            v, nguon = _doc_viec_kq(vid)
            if nguon != "bak-tam":
                break
            if time.time() > het:
                _nhat_ky(f"việc {vid}: tệp việc bị khoá quá {CHO_VIEC_BI_KHOA:g} s — KHÔNG ghi đè từ bản lưu cũ")
                raise OSError(f"tệp việc {vid} đang bị chương trình khác khoá (diệt virus / sao lưu?) — chưa ghi được, thử lại sau")
            time.sleep(0.2)
        kq = fn(v)
        v["cap_nhat"] = time.time()
        ghi_json(_p_viec(vid), v)
        return kq


def them_tin(vid, vai, noi_dung="", **kv):
    """vai: nguoi_dung | claude | cong_cu | hoi | video | loi | he_thong"""
    def f(v):
        tin = dict(kv, vai=vai, noi_dung=noi_dung, luc=time.time())
        v["tin"].append(tin)
        if vai == "hoi":
            v["cho_tra_loi"] = True             # Claude đang hỏi → Studio nhắc người dùng trả lời
        elif vai == "nguoi_dung":
            v["cho_tra_loi"] = False
        v["tin"] = v["tin"][-1500:]
        if vai == "nguoi_dung" and v["ten"] in ("Việc mới", "") and noi_dung:
            v["ten"] = re.sub(r"\s+", " ", noi_dung).strip()[:60]
    try:
        sua_viec(vid, f)
    except KeyError:
        pass


_DS_VIEC_CACHE = {}


_TIM_VIEC_CACHE = {}


def tim_viec(q, n=20):
    """1.4.2 (V8-5): tìm việc theo TÊN và NỘI DUNG chat (không dấu, không phân biệt hoa thường) → [{id, ho_so, ten, loai, trich}],
    mới trước. Chữ của từng việc nhớ theo (mtime, cỡ) tệp — gõ tìm liên tục không đọc lại mọi tệp."""
    k = khong_dau(str(q or "")).lower().strip()
    if len(k) < 2:
        return []
    kq = []
    try:
        ds = os.listdir(VIEC)
    except OSError:
        return []
    for f in ds:
        if not f.endswith(".json"):
            continue
        p = os.path.join(VIEC, f)
        try:
            st = os.stat(p); dau = (st.st_mtime, st.st_size)
        except OSError:
            continue
        c = _TIM_VIEC_CACHE.get(p)
        if not c or c[0] != dau:
            v = doc_json(p)
            if not isinstance(v, dict) or not v.get("id"):
                continue
            tin = [str(t.get("noi_dung") or "") for t in (v.get("tin") or []) if isinstance(t, dict) and t.get("vai") in ("claude", "nguoi_dung")]
            goc = "\n".join([str(v.get("ten") or "")] + tin)
            c = (dau, {"id": v["id"], "ho_so": v.get("ho_so"), "ten": v.get("ten"), "loai": v.get("loai", "dung"),
                       "cap_nhat": v.get("cap_nhat") or 0}, goc, khong_dau(goc).lower())
            _TIM_VIEC_CACHE[p] = c
        i = c[3].find(k)
        if i < 0:
            continue
        a = max(0, i - 40)
        trich = c[2][a:i + len(k) + 60].replace("\n", " ")
        kq.append(dict(c[1], trich=("…" if a else "") + trich + "…"))
    kq.sort(key=lambda x: -(x.get("cap_nhat") or 0))
    return kq[:n]


def ds_viec(ho_so=None):
    """1.2.19 (F7): tóm tắt từng việc được nhớ theo (mtime, cỡ) tệp — UI hỏi mỗi 1,2 s không còn đọc + parse mọi tệp việc"""
    kq = []
    for f in os.listdir(VIEC):
        if not f.endswith(".json"):
            continue
        p = os.path.join(VIEC, f)
        try:
            st = os.stat(p); dau = (st.st_mtime, st.st_size)
        except OSError:
            continue
        c = _DS_VIEC_CACHE.get(p)
        if c and c[0] == dau:
            tom = c[1]
        else:
            v = doc_json(p)                              # 1.2.23 (T1-06): tệp hỏng → bản lưu .bak (doc_json tự lấy)
            if not v:
                continue
            try:                                         # 1.2.23: MỘT tệp việc lệch dạng không được làm gãy cả danh sách
                cuoi = next((t for t in reversed(v["tin"]) if isinstance(t, dict) and t.get("vai") in ("claude", "nguoi_dung")), None)
                tom = {"id": v["id"], "ho_so": v["ho_so"], "ten": v["ten"], "loai": v.get("loai", "dung"),
                       "cap_nhat": v["cap_nhat"], "tao_luc": v["tao_luc"], "so_tin": len(v["tin"]), "cho": bool(v.get("cho_tra_loi")),
                       "cuoi": str((cuoi or {}).get("noi_dung", ""))[:120]}
            except (KeyError, TypeError, AttributeError) as e:
                if (p, dau) not in _DA_BAO_HONG:
                    _DA_BAO_HONG.add((p, dau))
                    _nhat_ky(f"việc {f}: không đúng dạng ({type(e).__name__}: {e}) — không hiện trong danh sách")
                continue
            _DS_VIEC_CACHE[p] = (dau, tom)
        if ho_so and tom.get("ho_so") != ho_so:
            continue
        kq.append(dict(tom))
    return sorted(kq, key=lambda x: -x["cap_nhat"])


def xoa_viec(vid):
    with khoa():
        try:
            xoa_kem_bak(_p_viec(vid))          # 1.2.23 (T1-06): xoá cả bản lưu .bak — việc đã xoá không sống lại
        except FileNotFoundError:
            raise KeyError(vid)                 # R1: việc không có → route trả 404, không nổ 500 (bản cũ cũng vậy)


def dau_moc_viec():
    """{id: cap_nhat} — để giao diện biết việc nào vừa đổi mà không phải tải lại tất cả."""
    kq = {}
    for f in os.listdir(VIEC):
        if f.endswith(".json"):
            with contextlib.suppress(OSError):
                kq[f[:-5]] = os.path.getmtime(os.path.join(VIEC, f))
    return kq


# ---------------------------------------------------------------- hệ thống: phiên bản, bản quyền, cập nhật
_CACHE = {}


_NHO_KHOA = {}
_NHO_KHOA_CHUNG = threading.Lock()


def _nho(khoa_, giay, fn):
    """nhớ kết quả fn() `giay` giây. 1.2.23 (T1-13): khoá theo khoá_ — nhiều request cùng lúc khi hết hạn chờ CHUNG một lượt
    tính (bản cũ mỗi request /api/tong-quan 1,2 s lại chạy thêm một lượt song song)."""
    o = _CACHE.get(khoa_)
    if o and time.time() - o[0] < giay:
        return o[1]
    with _NHO_KHOA_CHUNG:
        k = _NHO_KHOA.setdefault(khoa_, threading.Lock())
    with k:
        o = _CACHE.get(khoa_)
        if o and time.time() - o[0] < giay:          # luồng khác vừa tính xong trong lúc chờ
            return o[1]
        kq = fn()
        _CACHE[khoa_] = (time.time(), kq)
        return kq


def phien_ban_tren_dia():
    """VERSION hiện có trên đĩa (đọc mỗi lần gọi)"""
    return doc_chu(os.path.join(SKILL, "VERSION")).strip() or "?"


_BAN_LUC_NAP = phien_ban_tren_dia()


def phien_ban():
    """1.2.23 (T2-16): phiên bản của MÃ ĐANG CHẠY = VERSION lúc tiến trình nạp du_lieu (server khởi động), không đọc lại đĩa. Tệp bị chép
    đè khi server cũ còn chạy (bộ cài / chép tay) thì /api/ping vẫn trả bản cũ → mo.py so với VERSION trên đĩa, khác thì tắt bản cũ rồi
    bật bản mới (bản trước đọc đĩa mỗi lần nên ping luôn "khớp"). Cập nhật trong app luôn khởi động lại server nên giá trị này tự mới."""
    return _BAN_LUC_NAP


def ma_data():
    """1.2.23 (A-18): định danh thư mục dữ liệu Studio (≈ tài khoản hệ điều hành). server.py trả trong /api/ping
    (`"ma_data": D.ma_data()`) để mo.py chỉ nhận Studio CỦA MÌNH, không mở vào Studio của tài khoản khác trên cùng máy.
    PHẢI giống hệt mo.ma_data()."""
    d = os.path.normcase(os.path.realpath(os.path.expanduser(DATA)))
    return hashlib.sha256(unicodedata.normalize("NFC", d).encode("utf-8")).hexdigest()[:16]


# ---- bản quyền (1.2.23 T1-13) — "KHÔNG KIỂM ĐƯỢC" (quá hạn khi máy dựng nặng, script lỗi) ≠ "KHÔNG HỢP LỆ".
# Kiểm không được → giữ kết quả RÕ gần nhất của phiên chạy này (hợp lệ thì vẫn mở chat), thử lại sau 30 s ở luồng nền.
# Chỉ khoá khi ban_quyen.py gac trả rõ: chưa kích hoạt / hết hạn / toàn vẹn / điều khoản. Kết quả rõ chỉ nhớ trong RAM —
# không ghi đĩa (một tệp "hợp lệ" ngoài gói là cửa mở bản quyền mà kiểm toàn vẹn gói không thấy).
BQ_HAN_OK = 300              # giây — kết quả rõ được dùng lại
BQ_HAN_LOI = 30              # giây — sau một lần không kiểm được thì thử lại
BQ_CHO_DONG_BO = 30          # giây — lần kiểm đầu tiên (chưa có kết quả nào) / làm mới bắt buộc: request chờ
BQ_CHO_NEN = 90              # giây — lần kiểm ở luồng nền (không ai chờ): cho máy đang dựng nặng đủ thời gian
_BQ = {"kq": None, "luc": 0.0, "ro": None, "dang_nen": False}
_BQ_TRANG = threading.Lock()  # giữ _BQ nhất quán
_BQ_CHAY = threading.Lock()   # mỗi lúc chỉ MỘT tiến trình ban_quyen.py gac


def _kiem_bq(toi_da):
    """chạy ban_quyen.py gac → {hop_le, loai, chu} (kết quả rõ) hoặc {..., _loi_kiem: True} khi không kiểm được.
    1.2.23 (B-20): bỏ cửa sau «có tệp NGUOI-BAN là hợp lệ» ở Studio — ai cũng tạo được tệp rỗng đó. Máy người bán do ban_quyen.py
    (một nguồn duy nhất, đường kiểm thẻ ký số) quyết định, Studio chỉ hỏi nó."""

    def loi(chu):
        return {"hop_le": False, "loai": "loi", "chu": chu, "_loi_kiem": True}
    try:
        rc, out = chay_script("ban_quyen.py", "gac", toi_da=toi_da)
    except subprocess.TimeoutExpired:
        return loi(f"chưa kiểm xong bản quyền sau {toi_da} giây (máy đang bận) — Studio tự kiểm lại, KHÔNG cần nhập lại mã")
    except OSError as e:
        return loi(f"không chạy được bộ kiểm bản quyền ({type(e).__name__}: {e}) — Studio tự kiểm lại sau {BQ_HAN_LOI} giây")
    dong = [l for l in out.splitlines() if l.strip().startswith("{")]
    try:
        j = json.loads(dong[-1])
    except (IndexError, ValueError):
        return loi(f"bộ kiểm bản quyền trả kết quả lạ (mã {rc}): {out.strip()[-200:] or 'không in gì'} — Studio tự kiểm lại sau {BQ_HAN_LOI} giây")
    if not isinstance(j, dict) or "ok" not in j:
        return loi(f"bộ kiểm bản quyền trả kết quả thiếu trường 'ok' (mã {rc}) — Studio tự kiểm lại sau {BQ_HAN_LOI} giây")
    return {"hop_le": bool(j.get("ok")), "loai": j.get("loai", ""), "chu": j.get("tb", "")}


def _xem_bq():
    """kết quả để hiện / gác (gọi khi giữ _BQ_TRANG hoặc chấp nhận đọc lệch nhẹ). None = chưa kiểm lần nào."""
    kq, ro = _BQ["kq"], _BQ["ro"]
    if kq is None:
        return None
    if kq.get("_loi_kiem"):
        if ro is not None:                              # giữ kết quả rõ gần nhất; ghi chú lần kiểm vừa hỏng
            return dict(ro, kiem_loi=kq["chu"])
        return {"hop_le": False, "loai": "loi", "chu": kq["chu"]}
    return dict(kq)


def _lam_moi_bq(toi_da, chi_khi_chua_co=False):
    with _BQ_CHAY:
        if chi_khi_chua_co and _BQ["kq"] is not None:  # luồng khác vừa kiểm xong trong lúc mình chờ → dùng luôn
            return
        kq = _kiem_bq(toi_da)
        with _BQ_TRANG:
            _BQ["kq"], _BQ["luc"] = kq, time.time()
            if not kq.get("_loi_kiem"):
                _BQ["ro"] = kq
            _CACHE["bq"] = (_BQ["luc"], _xem_bq())
    if kq.get("_loi_kiem"):
        _nhat_ky("bản quyền: " + kq["chu"] + (" (giữ kết quả rõ gần nhất)" if _BQ["ro"] else " (chưa có kết quả rõ nào)"))


def _lam_moi_bq_nen():
    with _BQ_TRANG:
        if _BQ["dang_nen"]:
            return
        _BQ["dang_nen"] = True

    def lam():
        try:
            _lam_moi_bq(BQ_CHO_NEN)
        except Exception as e:                          # không để luồng nền chết im lặng
            _nhat_ky(f"bản quyền: luồng kiểm nền lỗi {type(e).__name__}: {e}")
        finally:
            _BQ["dang_nen"] = False
    threading.Thread(target=lam, daemon=True, name="kiem-ban-quyen").start()


def ban_quyen(lam_moi=False):
    """→ {hop_le, loai, chu[, kiem_loi]}. lam_moi=True (sau kích hoạt / đồng ý điều khoản / gia hạn): kiểm NGAY và chờ.
    Bình thường: còn hạn → trả nhớ; hết hạn (hoặc ai đó _CACHE.pop('bq')) → trả kết quả đang có NGAY và kiểm lại ở luồng nền
    (/api/tong-quan không bao giờ chờ ban_quyen.py nữa); chưa có kết quả nào (lần đầu) → kiểm đồng bộ, request cùng lúc chờ chung."""
    if lam_moi:
        _lam_moi_bq(BQ_CHO_DONG_BO)
        return _xem_bq()
    with _BQ_TRANG:
        kq, o = _BQ["kq"], _CACHE.get("bq")
        han = BQ_HAN_LOI if (kq and kq.get("_loi_kiem")) else BQ_HAN_OK
        con_han = kq is not None and o is not None and time.time() - _BQ["luc"] < han
        xem = _xem_bq()
    if con_han:
        return xem
    if kq is not None:
        _lam_moi_bq_nen()
        return xem
    _lam_moi_bq(BQ_CHO_DONG_BO, chi_khi_chua_co=True)
    return _xem_bq()


def dieu_khoan():
    """1.2.22: điều khoản sử dụng đi kèm gói + đã đồng ý chưa (ban_quyen.py dieu-khoan)"""
    try:
        txt = doc_chu(os.path.join(SKILL, "DIEU-KHOAN.md"))
    except Exception:
        txt = ""
    try:
        rc, out = chay_script("ban_quyen.py", "dieu-khoan", toi_da=30)
        j = json.loads(out.strip().splitlines()[-1])
    except Exception:
        j = {}
    return {"phien_ban": j.get("phien_ban", ""), "da_dong_y": bool(j.get("da_dong_y")), "noi_dung": txt}


def dong_y_dieu_khoan(ma=None, can_may_chu=False):
    """→ (ok, thông báo). can_may_chu: lúc kích hoạt — máy chủ phải ghi nhận được thì mới cho đi tiếp"""
    args = ["dong-y"] + ([ma] if ma else []) + (["--can-may-chu"] if can_may_chu else [])
    try:
        rc, out = chay_script("ban_quyen.py", *args, toi_da=40)
        j = json.loads(out.strip().splitlines()[-1])
    except Exception as e:
        return False, f"không ghi nhận được: {e}"
    _CACHE.pop("bq", None)
    return bool(j.get("ok")), j.get("tb", "")


def gac():
    """Cổng cho server gọi trước khi cho chat/chạy Claude. Máy người bán luôn mở."""
    bq = ban_quyen()
    return {"ok": bq["hop_le"], "loai": bq.get("loai", ""), "chu": bq.get("chu", "")}


_TEP_NHIP = os.path.join(DATA, ".nhip-cuoi")
_NHIP_DANG = {"chay": False}


def nhip_dinh_ky(ep=False):
    """Gói tháng gọi về máy chủ ~mỗi giờ để gia hạn thẻ ngắn (ep=True: gọi ngay và CHỜ, cho nút 'đã gia hạn').
    1.2.21: không ép → chạy ở LUỒNG NỀN, không bao giờ chặn request /api/tong-quan (bản cũ khựng giao diện tới 12 s)."""
    # 1.2.23 (B-20): không còn bỏ nhịp theo tệp NGUOI-BAN — ban_quyen.py nhip tự biết máy nào không cần gia hạn
    try:
        t = float(doc_chu(_TEP_NHIP, "0").strip() or 0)
    except Exception:
        t = 0
    if not ep and time.time() - t < 3600:
        return

    def lam():
        try:
            ghi_chu(_TEP_NHIP, str(time.time()))             # 1.2.23 (T1-06): ghi nguyên tử, đóng tệp
            chay_script("ban_quyen.py", "nhip", toi_da=12)
        except Exception as e:                  # mất mạng / quá hạn: lần sau (sau 1 giờ) gọi lại — không im lặng
            _nhat_ky(f"nhịp gia hạn bản quyền chưa được ({type(e).__name__}: {e})")
        finally:
            _CACHE.pop("bq", None)      # trạng thái bản quyền đọc lại sau khi nhịp
            _NHIP_DANG["chay"] = False
    if ep:
        _NHIP_DANG["chay"] = True
        lam()
        return
    if _NHIP_DANG["chay"]:
        return
    _NHIP_DANG["chay"] = True
    import threading
    threading.Thread(target=lam, daemon=True).start()


def da_cai():
    selected = python_da_chon()
    if selected:
        return True
    # Studio thường chạy bằng chính Python của skill (.venv) — chỉ cần .venv có thật là đã cài
    p = os.path.join(SKILL, ".venv", "Scripts", "python.exe") if WIN else os.path.join(SKILL, ".venv", "bin", "python")
    return os.path.isfile(p)


def he_thong():
    nhip_dinh_ky()      # gói tháng: tự gia hạn thẻ theo giờ (có throttle, không chặn UI quá lâu)
    return {"phien_ban": phien_ban(), "ban_quyen": ban_quyen(), "da_cai": da_cai(),
            "cap_nhat": _CACHE.get("cn", (0, None))[1]}


# ---------------------------------------------------------------- cài đặt của khách (cai-dat.json — kế hoạch 1.2.21 mục 1a)
CAI_DAT = os.path.join(DATA, "cai-dat.json")
MAC_DINH_CAI_DAT = {
    "model": "claude-opus-5-5", "model_nhanh": "", "effort": "",
    "song_song": "",                    # "" = tự động theo máy · "N" bất kỳ ≥ 1 (không còn trần 4)
    "tang_toc": "auto",                 # auto | cpu → mọi tiến trình con nhận STUDIO_CPU_ONLY=1
    "che_do_ai": "v4",                  # 1.3.0: v4 (đạo diễn một vòng, chỉ công cụ Studio) | mot_lan | nhieu_luot (đường 1.2.x — để so sánh)
    "cong_ai": "goi",                   # 1.3.0: goi (gói Claude Pro/Max đăng nhập trong Claude Code) | api_key (khoá API Anthropic của khách)
    "khoa_api": "",                     # 1.3.0: khoá API của khách khi cong_ai = api_key (chỉ lưu trên máy này)
    "phien_soat": False,                # 1.3.0 (C4.4) — anh chốt 26/11 TẮT mặc định (tốn token): lượt AI ngữ cảnh sạch soát thành phẩm trước khi giao
    "bo_nao_thu_thu": True,             # 1.3.0: lượt AI ngữ cảnh sạch phân loại góp ý chưa xử lý vào bộ não kênh
    # 1.2.25 (studio/phien.py): phiên Claude của chat dài quá N token → nén (/compact) hoặc phiên mới + bàn giao; 0 = giữ phiên mãi như bản cũ
    "nguong_phien": 150000, "nen_phien": True,
    "model_phu": "sonnet",              # 1.2.25: lượt SỬA LỖI MÁY CHẶN của luồng một lần ("" / giong_chinh = như lượt chính)
    "ghi_nho_ai": "theo_kenh",          # 1.2.25: ghi nhớ tự động của Claude Code: theo_kenh | tat
    "don_rac": {"tu_dong": True, "o_trong_toi_thieu_gb": 10, "giu_cache_ngay": 3},
    "ffmpeg_im_toi_da_giay": 300,       # ffmpeg không tiến trong N giây = treo (lõi đọc qua env STUDIO_FFMPEG_IM_TOI_DA)
    "toi_da_buoc": 0,                   # 0 = không giới hạn (chỉ cấu hình, không UI)
    "cong_kho": 4789,                   # máy chủ kho v3 (server_thu.py) — server + app.js cùng đọc
    "cap_nhat_tuy_chon": False,         # True = bản mới không bắt buộc
    "cn_hong": 0, "cn_hoan": 0,         # cập nhật tự động hỏng mấy lần · hoãn ép tới (epoch) — lưu đĩa, mở lại không quên
}
# tên hiển thị của vài model quen; model KHÁC vẫn nhập được dạng chuỗi tự do (^[a-z0-9.\-]+$)
TEN_MODEL = {"claude-opus-5-5": "Opus 5.5", "claude-sonnet-5-5": "Sonnet 5.5", "claude-fable-5-2": "Fable 5.2",
             "claude-haiku-5-5": "Haiku 5.5"}


def cai_dat_cong_khai():
    """cài đặt gửi cho giao diện: KHÔNG kèm khoá API thật (1.3.0 L4) — chỉ báo có khoá hay chưa"""
    d = cai_dat()
    d["co_khoa_api"] = bool(d.pop("khoa_api", ""))
    return d
MODEL_HOP_LE = re.compile(r"^[a-z0-9.\-]{1,80}$")


def cai_dat():
    d = json.loads(json.dumps(MAC_DINH_CAI_DAT))
    cu = doc_json(CAI_DAT) or {}
    for k, v in cu.items():
        if k == "don_rac":
            if isinstance(v, dict):                 # R1: tệp cũ ghi don_rac không phải dict → giữ mặc định, không làm don_rac.cau_hinh() nổ
                d["don_rac"].update(v)
        else:
            d[k] = v
    return d


def kiem_cai_dat(b):
    """giá trị người dùng gửi lên /api/cai-dat → dict đã kiểm; sai → ValueError (route trả 400). Chỉ nhận khoá có trong MAC_DINH."""
    moi = {}
    if "model" in b:
        m = str(b.get("model") or "").strip()
        if m and not MODEL_HOP_LE.match(m):
            raise ValueError("model không hợp lệ (chỉ a-z, 0-9, dấu chấm, gạch ngang)")
        moi["model"] = m
    if "model_nhanh" in b:
        m = str(b.get("model_nhanh") or "").strip()
        if m and not MODEL_HOP_LE.match(m):
            raise ValueError("model_nhanh không hợp lệ")
        moi["model_nhanh"] = m
    if "effort" in b:
        e = str(b.get("effort") or "").strip()
        if e and e not in ("low", "medium", "high", "max"):
            raise ValueError("effort phải là low/medium/high/max hoặc để trống")
        moi["effort"] = e
    if "song_song" in b:
        ss = str(b.get("song_song") or "").strip()
        if ss and not (ss.isdigit() and int(ss) >= 1):
            raise ValueError("số việc dựng cùng lúc phải là số nguyên ≥ 1 hoặc để trống (tự động)")
        moi["song_song"] = str(int(ss)) if ss else ""
    if "tang_toc" in b:
        t = str(b.get("tang_toc") or "auto").strip()
        if t not in ("auto", "cpu"):
            raise ValueError("tang_toc phải là auto hoặc cpu")
        moi["tang_toc"] = t
        moi["tang_toc_khach"] = (t == "cpu")          # 1.4.2: KHÁCH tự tắt card (nút Cài đặt) → bản nâng cấp không tự bật lại
    if "che_do_ai" in b:
        t = str(b.get("che_do_ai") or "v4").strip()
        if t not in ("v4", "mot_lan", "nhieu_luot"):
            raise ValueError("che_do_ai phải là v4, mot_lan hoặc nhieu_luot")
        moi["che_do_ai"] = t
    if "cong_ai" in b:                       # 1.3.0
        t = str(b.get("cong_ai") or "goi").strip()
        if t not in ("goi", "api_key"):
            raise ValueError("cong_ai phải là goi hoặc api_key")
        moi["cong_ai"] = t
    if "khoa_api" in b:
        k = str(b.get("khoa_api") or "").strip()
        if k and not re.fullmatch(r"sk-ant-[A-Za-z0-9_\-]{20,200}", k):
            raise ValueError("khoá API Anthropic có dạng sk-ant-…")
        moi["khoa_api"] = k
    if "nguong_phien" in b:                  # 1.2.25
        try:
            n = int(float(b.get("nguong_phien") or 0))
        except (TypeError, ValueError, OverflowError):   # 1.4.2 (L10-10): 1e309 → 400, không 500
            raise ValueError("nguong_phien phải là số token (0 = tắt)")
        if n and not 40000 <= n <= 2000000:
            raise ValueError("nguong_phien phải từ 40 000 tới 2 000 000 token, hoặc 0 để tắt")
        moi["nguong_phien"] = n
    if "nen_phien" in b:
        moi["nen_phien"] = bool(b.get("nen_phien"))
    if "model_phu" in b:
        m = str(b.get("model_phu") or "").strip()
        if m and m != "giong_chinh" and not MODEL_HOP_LE.match(m):
            raise ValueError("model_phu không hợp lệ")
        moi["model_phu"] = m
    if "ghi_nho_ai" in b:
        t = str(b.get("ghi_nho_ai") or "theo_kenh").strip()
        if t not in ("theo_kenh", "tat"):
            raise ValueError("ghi_nho_ai phải là theo_kenh hoặc tat")
        moi["ghi_nho_ai"] = t
    if "don_rac" in b:
        dr = b.get("don_rac")
        if not isinstance(dr, dict):
            raise ValueError("don_rac phải là một đối tượng")
        ra = dict(cai_dat()["don_rac"])
        if "tu_dong" in dr:
            ra["tu_dong"] = bool(dr["tu_dong"])
        for k, lo, cao in (("o_trong_toi_thieu_gb", 0, 10000), ("giu_cache_ngay", 0, 3650)):
            if k in dr:
                try:
                    v = float(dr[k])
                except (TypeError, ValueError, OverflowError):   # 1.4.2 (L10-10): 1e309 → 400, không 500
                    raise ValueError(f"don_rac.{k} phải là số")
                if not (lo <= v <= cao):
                    raise ValueError(f"don_rac.{k} phải trong {lo}–{cao}")
                ra[k] = int(v) if v == int(v) else v
        moi["don_rac"] = ra
    for k, lo, cao in (("ffmpeg_im_toi_da_giay", 10, 86400), ("toi_da_buoc", 0, 100000), ("cong_kho", 1024, 65535)):
        if k in b:
            try:
                v = int(b[k])
            except (TypeError, ValueError, OverflowError):   # 1.4.2 (L10-10): 1e309 → 400, không 500
                raise ValueError(f"{k} phải là số nguyên")
            if not (lo <= v <= cao):
                raise ValueError(f"{k} phải trong {lo}–{cao}")
            moi[k] = v
    if "cap_nhat_tuy_chon" in b:
        moi["cap_nhat_tuy_chon"] = bool(b["cap_nhat_tuy_chon"])
    return moi


def luu_cai_dat(moi):
    """ghi cai-dat.json (đọc-sửa-ghi, .tmp rồi os.replace). Khoá lạ bị bỏ. R1: đọc-sửa-ghi trong khoá dữ liệu (hai request UI gần nhau không mất khoá)."""
    with khoa():
        d = cai_dat()
        d.update({k: v for k, v in moi.items() if k in MAC_DINH_CAI_DAT})
        ghi_json(CAI_DAT, d)
    return d


TONG_SO = ("token", "doc_dem", "ghi_dem", "vao", "ra", "so_goi")


def ghi_luot(vid, m, so_do=None):
    """bản ghi `result` của Claude Code → 1 lượt: thời gian / số bước / lỗi.
    1.2.25: kèm SỐ ĐO TOKEN của lượt (so_do do động cơ cộng từ từng lần gọi: token, đọc/ghi bộ đệm, vào, ra, số lần gọi, ngữ cảnh lớn nhất
    và cuối lượt, mô hình, loại lượt, phiên mới?) — để làm mới phiên khi ngữ cảnh quá lớn, hiện cho khách, gửi số đo về máy chủ.
    (1.2.21 bỏ đo token → cả người bán lẫn khách không biết việc nào đốt bao nhiêu: đo khách HC 21/11.) → bản ghi lượt"""
    luot = {"luc": time.time(), "giay": round((m.get("duration_ms") or 0) / 1000, 1), "so_buoc": m.get("num_turns"), "loi": bool(m.get("is_error"))}
    if isinstance(so_do, dict):
        luot.update({k: so_do[k] for k in (*TONG_SO, "ngu_canh_max", "ngu_canh_cuoi", "model", "loai", "phien_moi", "uoc_tinh") if k in so_do})

    def f(x):
        x.setdefault("luot", []).append(luot)
        x["luot"] = x["luot"][-200:]
        t = x.setdefault("tong", {"so_luot": 0, "giay": 0.0})
        for k in [k for k in list(t) if k not in ("so_luot", "giay", *TONG_SO)]:
            t.pop(k, None)                              # dọn số USD của bản cũ
        t["so_luot"] = t.get("so_luot", 0) + 1
        t["giay"] = round(t.get("giay", 0) + luot["giay"], 1)
        for k in TONG_SO:
            if isinstance(luot.get(k), (int, float)):
                t[k] = t.get(k, 0) + luot[k]
        if isinstance(luot.get("ngu_canh_cuoi"), (int, float)) and luot["ngu_canh_cuoi"] > 0 and not (so_do or {}).get("phien_rieng"):
            x["ngu_canh"] = int(luot["ngu_canh_cuoi"])   # ngữ cảnh của phiên CHÍNH sau lượt này (để quyết làm mới phiên)
            x["ngu_canh_phien"] = x.get("phien")        # số đo thuộc phiên nào (phiên đổi → đo lại từ nhật ký phiên)
    try:
        sua_viec(vid, f)
    except Exception:
        pass
    return luot
