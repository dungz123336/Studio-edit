#!/usr/bin/env python3
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""CẬP NHẬT SKILL — thay lớp của người bán, KHÔNG BAO GIỜ đụng dữ liệu của người dùng.

    python3 cap_nhat.py kiem              # có bản mới không? (nhanh, mất mạng thì im lặng)
    python3 cap_nhat.py tai               # 1.2.23: CHỈ tải gói bản mới (nối tiếp được, chạy nền lúc nào cũng được) — in "ĐÃ TẢI ĐỦ"
    python3 cap_nhat.py cai               # tải bản mới nhất từ máy chủ (cần đã kích hoạt bản quyền) rồi cài
    python3 cap_nhat.py cai <file.zip>    # cài từ zip người bán gửi (kèm <file.zip>.chuky.json)
Mọi bản cập nhật phải mang chữ ký số của người bán (ky_so.KHOA_CAP_NHAT) — sai chữ ký là không cài.
    python3 cap_nhat.py lui               # quay về bản trước (bản sao ở .ban-cu/)
    python3 cap_nhat.py phuc-hoi          # 1.2.23: lần cài trước bị ngắt giữa chừng (còn cờ .dang-cap-nhat.json) → quay về bản trước

Không bao giờ ghi đè / xoá: hồ sơ người dùng (nao/ca-nhan/* trừ _mau), bài tự học (nao/kien-thuc/cua-toi/, nao/cong-thuc-hoc/),
cau-hinh.json, .venv, tai-nguyen/, dự án và video. Chỉ thay các file có trong TEP-GOI.json của gói.

1.2.23:
- Tải NỐI TIẾP (T2-06): gói tải vào STUDIO_DATA/cap-nhat-tam/<phiên bản>-<sha>.zip.part; chạy lại thì gửi `Range` tải tiếp phần còn
  thiếu (máy chủ không hỗ trợ thì tải lại từ đầu, có báo). Đứng im 120 s không thêm byte → thử lại có lùi dần; lần thử nào đưa
  tệp vượt MỐC CAO NHẤT đã có thì đếm lại; 6 lần liền không vượt mốc (kể cả máy chủ bỏ qua Range rồi đứt) → dừng, báo rõ, GIỮ
  phần đã tải. Dòng tiến độ: `TẢI x/y MB · tốc độ · còn ~`.
- CÀI CÓ GIAO DỊCH (C-18): sao lưu đúng các tệp sắp bị thay/gỡ → ghi cờ `.dang-cap-nhat.json` → thay từng tệp bằng os.replace
  (thử lại khi tệp đang bị phần mềm diệt virus giữ) → hỏng giữa chừng tự quay về bản trước; máy tắt giữa chừng thì lần chạy sau
  (hoặc `phuc-hoi`) thấy cờ và quay về trước khi làm gì khác. Dọn theo thứ tự: khôi phục → XOÁ CỜ → bỏ bản sao (đổi tên ẩn
  `.xoa-*` rồi rmtree); `lui` cũng ghi cờ; cờ đánh dấu `xong` = cài đã xong, chỉ dọn cờ (C-18 vòng 3).
- Sau khi cài: `ban_do_kho.py lap-neu-cu --chi-sua` (trần 120 s) xếp lại bản đồ kho lập bằng luật cũ (C-28).
- KHOÁ (T2-07): cai / tai / lui / phuc-hoi giữ khoá hệ điều hành STUDIO_DATA/cap-nhat.lock (tự nhả khi tiến trình chết);
  lượt khác đang chạy → in "ĐANG CẬP NHẬT (lượt khác)" và thoát mã 75, không đụng thư mục tạm của lượt kia.
"""
import errno, hashlib, http.client, json, os, re, shutil, socket, subprocess, sys, tempfile, time, urllib.error, urllib.request, zipfile

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CU = os.path.join(SKILL, ".ban-cu")
DATA = os.path.expanduser(os.environ.get("STUDIO_DATA") or "~/.studio-edit-video")   # 1.2.21: tệp tạm tải về nằm ở thư mục dữ liệu, không vào RAM
CO = os.path.join(SKILL, ".dang-cap-nhat.json")          # 1.2.23 (C-18): cờ "đang thay tệp" — còn cờ = lần cài trước chưa xong
BAO_VE = ("nao/ca-nhan/", "nao/kien-thuc/cua-toi/", "nao/cong-thuc-hoc/", "cau-hinh.json", ".venv/", "tai-nguyen/", ".ban-cu/", ".nguoi-ban.json",
          ".ban-quyen.json", ".phieu-hien-tai.json", ".phieu-cu/", ".phieu2-hien-tai", ".dieu-khoan.json", ".dang-cap-nhat.json")
GIU_MAU = "nao/ca-nhan/_mau/"          # mẫu hồ sơ là của người bán → được cập nhật
MA_DANG_BAN = 75                        # T2-07: mã thoát khi một lượt cập nhật khác đang chạy (không phải lỗi cài)
CHO_IM = 120                            # T2-06: giây không nhận thêm byte nào thì coi là kết nối đứng → thử lại
THU_LAI_TOI_DA = 6                      # T2-06: số lần liền không tải thêm được byte nào thì dừng (giữ phần đã tải)


class LoiCapNhat(Exception):
    """lỗi có câu tiếng Việt cho người dùng — CLI in "DỪNG: …" và thoát mã 1"""


def _bao_loi(chu, buoc):
    """BAO-LOI (1.2.23): cập nhật thất bại / phải khôi phục → một báo lỗi `cap_nhat` (bao_loi làm sạch đường dẫn, gộp trùng 6 giờ).
    Không bao giờ ném lỗi, không bao giờ chặn cập nhật."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import bao_loi
        return bao_loi.ghi("cap_nhat", f"{chu} (đang dùng bản {hien_tai()})", buoc=f"cap_nhat {buoc}")
    except Exception:
        return False


def duoc_thay(rel):
    rel = rel.replace(os.sep, "/")
    if rel.startswith(GIU_MAU):
        return True
    return not any(rel == b or rel.startswith(b) for b in BAO_VE)


def ver(s):
    return tuple(int(x) for x in s.strip().split("."))


def hien_tai():
    try:
        return open(os.path.join(SKILL, "VERSION"), encoding="utf-8").read().strip()
    except OSError:
        return "0.0.0"


def _doc_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _ghi_json(p, d):
    tam = f"{p}.{os.getpid()}.tmp"
    with open(tam, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tam, p)


def _cfg():
    """→ (địa chỉ gốc máy chủ, mã bản quyền, dấu máy)"""
    sys.path.insert(0, os.path.join(SKILL, "scripts"))
    import ban_quyen
    ma = ban_quyen._doc().get("ma", "")
    return ban_quyen.goc(), ma, ban_quyen.ma_may()


def _rq(url, ma, may):
    if not url.startswith("https://") and not url.startswith(("http://127.0.0.1", "http://localhost")):
        raise RuntimeError("từ chối tải qua kết nối không mã hoá (chỉ https)")
    return urllib.request.Request(url, headers={"X-Ma-Ban-Quyen": ma, "X-Ma-May": may,
                                               "User-Agent": "tro-ly-edit-video/" + hien_tai()})


def _tai(url, ma, may, toi_da=30):
    return urllib.request.urlopen(_rq(url, ma, may), timeout=toi_da).read()


# ---------------------------------------------------------------- khoá (T2-07)
_KHOA = {"f": None}


def _giu_khoa():
    """khoá hệ điều hành KHÔNG chờ trên STUDIO_DATA/cap-nhat.lock (msvcrt / fcntl — tự nhả khi tiến trình chết, kể cả bị giết).
    → True nếu giữ được (giữ tới hết tiến trình)."""
    if _KHOA["f"] is not None:
        return True
    os.makedirs(DATA, exist_ok=True)
    f = open(os.path.join(DATA, "cap-nhat.lock"), "a+")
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
        return False
    _KHOA["f"] = f
    return True


def _can_khoa():
    if not _giu_khoa():
        print("ĐANG CẬP NHẬT (lượt khác) — một lượt cập nhật khác đang chạy trên máy này; đợi lượt đó xong rồi xem lại "
              "(không mở lượt thứ hai để khỏi chép chồng tệp).", flush=True)
        sys.exit(MA_DANG_BAN)


# ---------------------------------------------------------------- tải nối tiếp (T2-06)
def _ten_an_toan(s):
    return re.sub(r"[^0-9A-Za-z.]", "_", str(s))[:40] or "x"


def _tep_goi(goc_tam, moi):
    """tệp cố định của một bản: <phiên bản>-<16 ký tự sha>.zip (.part khi chưa đủ) — chạy lại thì tải TIẾP, không xoá"""
    return os.path.join(goc_tam, f"{_ten_an_toan(moi['phien_ban'])}-{_ten_an_toan(moi['sha256'])[:16]}.zip")


def _o_trong(p):
    try:
        return shutil.disk_usage(p).free
    except OSError:
        return None


def _mb(n):
    return f"{n / 1e6:.1f}"


def _dau_206(r):
    """Content-Range "bytes a-b/T" → (a, T); T = 0 khi máy chủ không nói tổng"""
    m = re.match(r"bytes\s+(\d+)-\d+/(\d+|\*)", r.headers.get("Content-Range") or "")
    if not m:
        return None, 0
    return int(m.group(1)), (int(m.group(2)) if m.group(2) != "*" else 0)


def _la_loi_mang(e):
    return isinstance(e, (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, http.client.HTTPException))


def _tai_noi_tiep(url, ma, may, dich, sha_mong, cho_im=CHO_IM, thu_lai=THU_LAI_TOI_DA, ngu=time.sleep):
    """Tải về `dich` (.zip) qua tệp `dich + '.part'`, nối tiếp bằng Range. Đủ + đúng sha256 thì đổi tên thành `dich`. → dich.
    Lỗi không thử lại được (401/403/404, ổ đầy, ghi tệp hỏng, sai mã kiểm tra hai lần) → LoiCapNhat với câu rõ; phần đã tải được GIỮ
    (trừ khi sai mã kiểm tra)."""
    part = dich + ".part"
    lan_hong, da_lam_lai = 0, False
    # 1.2.23 (T2-06 vòng 2): đếm hỏng theo MỐC CAO NHẤT đã có trên đĩa — một lần thử chỉ được tính là "có tiến triển" khi tệp
    # .part dài hơn mốc cũ. Máy chủ bỏ qua Range (trả 200 → tải lại từ 0) mà mạng đứt sau mỗi vài MB thì lần nào cũng nhận được
    # byte nhưng không bao giờ vượt mốc → vẫn bị đếm, tới `thu_lai` lần thì DỪNG có câu rõ (trước: đặt lại bộ đếm mỗi khi nhận
    # được byte → thử lại vô hạn).
    moc = os.path.getsize(part) if os.path.isfile(part) else 0
    khong_range = False                                        # máy chủ đã từng bỏ qua Range trong lượt này
    while True:
        da = os.path.getsize(part) if os.path.isfile(part) else 0
        rq = _rq(url, ma, may)
        if da:
            rq.add_header("Range", f"bytes={da}-")
        try:
            with urllib.request.urlopen(rq, timeout=cho_im) as r:     # timeout = giây ĐỨNG IM tối đa cho mỗi lần đọc
                if r.status == 206:
                    bat_dau, tong = _dau_206(r)
                    if bat_dau != da:                                  # máy chủ trả đoạn khác chỗ dừng → bỏ phần cũ, tải lại từ đầu
                        lan_hong += 1
                        if lan_hong > thu_lai:
                            raise LoiCapNhat(f"máy chủ cập nhật trả sai đoạn tải tiếp {thu_lai} lần liền — chưa tải được gói; "
                                             "báo người bán (máy chủ trả Content-Range không đúng chỗ dừng).")
                        print("Máy chủ trả sai đoạn tải tiếp — tải lại từ đầu.", flush=True)
                        if os.path.isfile(part):
                            os.remove(part)
                        continue
                    mode = "ab"
                else:
                    if da:
                        khong_range = True
                        print("Máy chủ không hỗ trợ tải tiếp từ chỗ dừng — tải lại từ đầu.", flush=True)
                    mode, da = "wb", 0
                    tong = int(r.headers.get("Content-Length") or 0)
                if tong:
                    can = (tong - da) + 3 * tong + 50e6                  # phần còn tải + giải nén + sao lưu bản cũ
                    trong = _o_trong(os.path.dirname(part))
                    if trong is not None and trong < can:
                        raise LoiCapNhat(f"ổ chứa {os.path.dirname(part)} chỉ còn {_mb(trong)} MB trống — cần khoảng {_mb(can)} MB để tải, "
                                         "giải nén và sao lưu bản cũ. Dọn ổ rồi bấm cập nhật lại (phần đã tải được giữ).")
                t0, moc_in, moc_pham, da0 = time.time(), 0.0, -1, da
                with open(part, mode) as f:
                    while True:
                        k = r.read(1 << 18)
                        if not k:
                            break
                        f.write(k)
                        da += len(k)
                        pham = int(20 * da / tong) if tong else -1
                        bay_gio = time.time()
                        if pham != moc_pham or bay_gio - moc_in >= 10:
                            moc_pham, moc_in = pham, bay_gio
                            toc = (da - da0) / max(0.5, bay_gio - t0)
                            con = f" · còn ~{max(1, int((tong - da) / toc / 60 + 0.99))} phút" if tong and toc > 0 and da < tong else ""
                            print((f"TẢI {_mb(da)}/{_mb(tong)} MB" if tong else f"TẢI {_mb(da)} MB") + f" · {toc / 1e3:.0f} KB/s{con}", flush=True)
                    f.flush()
                    os.fsync(f.fileno())
                if tong and da < tong:
                    raise http.client.IncompleteRead(b"", tong - da)
        except urllib.error.HTTPError as e:
            if e.code == 416 and da:
                pass                                                   # đã có đủ → kiểm mã bên dưới
            elif e.code == 429 or e.code >= 500:
                lan_hong += 1
                if lan_hong > thu_lai:
                    raise LoiCapNhat(f"máy chủ cập nhật đang bận (trả {e.code}) sau {thu_lai} lần thử — phần đã tải được giữ, "
                                     "bấm cập nhật lại sau ít phút để tải tiếp.")
                cho = min(60, 5 * 2 ** (lan_hong - 1))
                print(f"Máy chủ bận (trả {e.code}) — thử lại sau {cho} giây (lần {lan_hong}/{thu_lai}).", flush=True)
                ngu(cho)
                continue
            else:
                try:
                    ly_do = json.loads(e.read().decode("utf-8", "replace")).get("loi", "")
                except Exception:
                    ly_do = ""
                raise LoiCapNhat(f"máy chủ từ chối tải gói ({e.code}{': ' + ly_do if ly_do else ''}).")
        except LoiCapNhat:
            raise
        except (OSError, http.client.HTTPException) as e:
            if getattr(e, "errno", None) == errno.ENOSPC:
                raise LoiCapNhat(f"ổ chứa {os.path.dirname(part)} đã đầy khi đang tải — dọn ổ rồi bấm cập nhật lại (phần đã tải được giữ).")
            if not _la_loi_mang(e):
                raise LoiCapNhat(f"không ghi được tệp tải về {part} ({type(e).__name__}: {e}) — kiểm quyền ghi / phần mềm diệt virus rồi cập nhật lại.")
            tren_dia = os.path.getsize(part) if os.path.isfile(part) else 0
            if tren_dia > moc:                                         # vượt mốc cao nhất → có tiến triển thật, đếm lại từ đầu
                moc, lan_hong = tren_dia, 0
            else:                                                      # không vượt mốc (đứng im, hoặc tải lại từ 0 rồi đứt sớm hơn)
                lan_hong += 1
            if lan_hong > thu_lai:
                if khong_range:
                    raise LoiCapNhat(f"máy chủ cập nhật không hỗ trợ tải tiếp từ chỗ dừng, mà mạng bị đứt trước khi tải hết gói "
                                     f"{lan_hong} lần liền ({type(e).__name__}; xa nhất được {_mb(moc)} MB). Chuyển sang mạng ổn định hơn "
                                     "(wifi / cáp) rồi bấm cập nhật lại; báo người bán bật tải tiếp (Range) trên máy chủ.")
                raise LoiCapNhat(f"mạng chập chờn: {lan_hong} lần liền không tải thêm được ({type(e).__name__}). "
                                 f"Đã giữ {_mb(tren_dia)} MB đã tải — bấm cập nhật lại khi mạng ổn để tải tiếp.")
            cho = min(60, 5 * 2 ** max(0, lan_hong - 1))
            print(f"Mạng gián đoạn ({type(e).__name__}) — đã có {_mb(da)} MB, thử tải tiếp sau {cho} giây.", flush=True)
            ngu(cho)
            continue
        # tải xong một lượt → kiểm toàn tệp
        if _sha_tep(part) == sha_mong:
            os.replace(part, dich)
            return dich
        try:
            os.remove(part)
        except OSError:
            pass
        if da_lam_lai:
            raise LoiCapNhat("tệp gói tải về không khớp mã kiểm tra trong chữ ký (đã thử tải lại từ đầu) — đã xoá; báo người bán.")
        da_lam_lai, moc, lan_hong = True, 0, 0
        print("Tệp tải về không khớp mã kiểm tra — xoá và tải lại từ đầu một lần.", flush=True)


def _sha_tep(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for k in iter(lambda: f.read(1 << 20), b""):
            h.update(k)
    return h.hexdigest()


def _khoa_ban_cu(ten):
    """thứ tự bản sao .ban-cu/<phiên bản>-<YYYYmmdd-HHMMSS>: theo SỐ phiên bản rồi mốc giờ (R1: sắp theo chuỗi thì 1.2.10 < 1.2.9 → xoá nhầm bản mới)"""
    v, _, moc = ten.partition("-")
    try:
        return (0, ver(v), moc)
    except ValueError:
        return (-1, (), ten)


def _ds_ban_sao():
    """bản sao HOÀN CHỈNH trong .ban-cu/ (bỏ thư mục ẩn .dang-sao-* của lần sao lưu dở), cũ → mới"""
    try:
        return sorted((d for d in os.listdir(CU) if os.path.isdir(os.path.join(CU, d)) and not d.startswith(".")), key=_khoa_ban_cu)
    except OSError:
        return []


def don_ban_cu(giu=1):
    """1.2.21 (1h): .ban-cu/ chỉ giữ bản mới nhất (mỗi bản ~51 MB) — gọi sau khi cài thành công. 1.2.23: dọn cả bản sao lưu dở."""
    ds = _ds_ban_sao()
    n = 0
    for d in ds[:-giu] if giu else ds:
        shutil.rmtree(os.path.join(CU, d), ignore_errors=True); n += 1
    try:
        for d in os.listdir(CU):
            if d.startswith((".dang-sao-", ".xoa-")):
                shutil.rmtree(os.path.join(CU, d), ignore_errors=True)
    except OSError:
        pass
    return n


def kiem_ky(moi):
    """bản cập nhật phải có chữ ký của người bán — máy chủ bị chiếm cũng không giả được"""
    import ky_so
    if not isinstance(moi, dict) or any(k not in moi for k in ("phien_ban", "tep", "sha256")):
        return False                            # R1: latest/chuky thiếu trường → coi như không có chữ ký (bản cũ nổ KeyError)
    nd = {k: moi[k] for k in ("phien_ban", "tep", "sha256")}
    try:
        return bool(ky_so.kiem(ky_so.KHOA_CAP_NHAT, ky_so.chuan(nd), moi.get("chu_ky", ""), bao_thieu=True))
    except ky_so.ThieuThuVien as e:                     # C-21: lỗi môi trường, không phải "bản cập nhật sai chữ ký"
        raise LoiCapNhat(f"chưa kiểm được chữ ký bản cập nhật — {e}")
    except Exception:
        return False


def kiem(im_lang=False):
    goc, ma, may = _cfg()
    try:
        moi = json.loads(_tai(goc + "/?duong=latest", ma, may, 4))
    except urllib.error.HTTPError as e:
        try:
            ly_do = json.loads(e.read()).get("loi", "")
        except Exception:
            ly_do = f"máy chủ trả {e.code}"
        print(f"Không nhận được bản mới: {ly_do} — dùng tiếp bản {hien_tai()}.")
        return None
    except Exception as e:
        if not im_lang:
            print(f"Không kiểm được bản mới ({type(e).__name__}) — dùng tiếp bản {hien_tai()}.")
        return None
    if not kiem_ky(moi):
        print("CẢNH BÁO: thông tin bản mới trên máy chủ KHÔNG có chữ ký hợp lệ của người bán — bỏ qua, báo người bán.")
        return None
    if ver(moi["phien_ban"]) > ver(hien_tai()):
        print(f"CÓ BẢN MỚI {moi['phien_ban']} (đang dùng {hien_tai()}). Cài: python3 scripts/cap_nhat.py cai")
        # 1.2.21: người bán ghi `bat_buoc: false` trong phat-hanh.json/latest → bản này không ép khách (Studio đọc dòng này)
        bb = moi.get("bat_buoc", True)
        print("BẮT BUỘC: " + ("0" if bb in (False, 0, "0", "false", "no") else "1"))
        print(moi.get("ghi_chu", "")[:800])
        return moi
    if not im_lang:
        print(f"Đang dùng bản mới nhất ({hien_tai()}).")
    return None


def _goc_tam():
    p = os.path.join(DATA, "cap-nhat-tam")               # 1.2.21: tệp tạm ở thư mục dữ liệu Studio (cùng ổ, không phình %TEMP%)
    os.makedirs(p, exist_ok=True)
    return p


def _don_tam(goc_tam, giu=()):
    """CHỈ gọi khi đang giữ khoá (T2-07): xoá thư mục giải nén dở của lượt trước + gói tải dở của bản KHÁC (giữ các tệp trong `giu`)"""
    giu = {os.path.normcase(os.path.abspath(p)) for p in giu}
    for d in os.listdir(goc_tam):
        p = os.path.join(goc_tam, d)
        if os.path.normcase(os.path.abspath(p)) in giu:
            continue
        if os.path.isdir(p):
            shutil.rmtree(p, ignore_errors=True)
        elif d.endswith((".zip", ".zip.part")):
            try:
                os.remove(p)
            except OSError:
                pass


def _tai_goi(moi):
    """tải (nối tiếp) gói của bản `moi` → đường dẫn zip đã khớp sha256"""
    goc_tam = _goc_tam()
    z = _tep_goi(goc_tam, moi)
    _don_tam(goc_tam, giu=(z, z + ".part"))
    if os.path.isfile(z):
        if _sha_tep(z) == moi["sha256"]:
            print("Gói bản mới đã tải đủ từ trước — dùng luôn.", flush=True)
            return z
        os.remove(z)
    goc, ma, may = _cfg()
    return _tai_noi_tiep(goc + "/?duong=tai&phien_ban=" + moi["phien_ban"], ma, may, z, moi["sha256"])


def tai():
    """1.2.23 (T2-06): chỉ tải gói bản mới (không cài) — Studio chạy nền lúc nào cũng được, kể cả khi đang dựng"""
    _can_khoa()
    moi = kiem()
    if not moi:
        return 0
    z = _tai_goi(moi)
    print(f"ĐÃ TẢI ĐỦ {moi['phien_ban']} — {z}", flush=True)
    return 0


# ---------------------------------------------------------------- thay tệp có giao dịch (C-18)
def _thu_lai(viec, lan=6):
    """Windows: tệp đang bị phần mềm diệt virus / tiến trình khác giữ → PermissionError tạm thời → thử lại có lùi (≈ 15 s)"""
    for i in range(lan):
        try:
            return viec()
        except PermissionError:
            if i == lan - 1:
                raise
            time.sleep(0.5 * 2 ** i)


def _thay_tep(nguon, dich):
    """chép nguon → <dich>.cap-nhat-tmp (cùng thư mục, cùng ổ) rồi os.replace — không bao giờ để lại tệp đích chép dở"""
    os.makedirs(os.path.dirname(dich), exist_ok=True)
    tam = dich + ".cap-nhat-tmp"
    try:
        shutil.copy2(nguon, tam)
        _thu_lai(lambda: os.replace(tam, dich))
    except BaseException:
        try:
            os.remove(tam)
        except OSError:
            pass
        raise


def _xoa_tep(p):
    if os.path.lexists(p):
        _thu_lai(lambda: os.remove(p))


def _xoa_co():
    """xoá cờ .dang-cap-nhat.json (thử lại khi Windows đang giữ tệp). Gọi TRƯỚC khi bỏ bản sao (C-18 vòng 3): bị ngắt sau bước này
    thì còn bản sao mà không còn cờ — vô hại; ngược lại (cờ còn, bản sao đã xoá dở) thì lần phuc_hoi sau gỡ nhầm tệp người bán."""
    if os.path.lexists(CO):
        _thu_lai(lambda: os.remove(CO))


def _bo_ban_sao(sl):
    """bỏ bản sao `sl` MỘT BƯỚC: đổi tên thành .ban-cu/.xoa-<tên> (ẩn — `_ds_ban_sao` không bao giờ thấy) rồi mới rmtree. Bị ngắt
    giữa rmtree chỉ để lại thư mục ẩn dở (don_ban_cu dọn), không bao giờ để lại một bản sao THIẾU tệp mà `lui` coi là đủ."""
    if not os.path.isdir(sl):
        return
    an = os.path.join(os.path.dirname(sl), ".xoa-" + os.path.basename(sl))
    try:
        if os.path.exists(an):
            shutil.rmtree(an, ignore_errors=True)
        _thu_lai(lambda: os.replace(sl, an))
    except OSError:
        an = sl                                              # không đổi tên được (tệp bị giữ) → xoá tại chỗ như cũ
    shutil.rmtree(an, ignore_errors=True)


def _khoi_phuc(sl, tep_moi):
    """đưa SKILL về đúng bản sao `sl`: chép lại các tệp CỦA NGƯỜI BÁN trong bản sao, gỡ tệp chỉ bản mới có. Gọi lại nhiều lần vẫn
    đúng (bản sao chưa xoá).
    1.2.23 (C-18 vòng 2): bỏ qua mọi tệp `not duoc_thay(rel)` — bản sao do cap_nhat.py CŨ (≤ 1.2.22) làm có chép cả dữ liệu người
    dùng (nao/cong-thuc-hoc/, .dieu-khoan.json, .phieu2-hien-tai… — BAO_VE cũ thiếu chúng); `lui` không bao giờ được đè dữ liệu
    người dùng mới hơn bằng bản cũ trong bản sao. Bản sao có TEP-GOI.json đọc được thì chỉ chép tệp có trong danh sách đó, trong
    `tep_moi` (tệp lần cài đã đụng tới) hoặc chính TEP-GOI.json — tệp lạ khác trong bản sao kiểu cũ (tệp chạy, nhật ký…) giữ nguyên."""
    try:
        cho_phep = set(_doc_json(os.path.join(sl, "TEP-GOI.json"))["tep"]) | {"TEP-GOI.json"} | {r.replace(os.sep, "/") for r in tep_moi}
    except (OSError, ValueError, KeyError, TypeError):
        cho_phep = None                                      # bản sao không có danh sách → chỉ lọc theo BAO_VE
    bo_qua = 0
    for r, _, fs in os.walk(sl):
        for f in fs:
            rel = os.path.relpath(os.path.join(r, f), sl)
            if not duoc_thay(rel) or (cho_phep is not None and rel.replace(os.sep, "/") not in cho_phep):
                bo_qua += 1
                continue
            _thay_tep(os.path.join(r, f), os.path.join(SKILL, rel))
    if bo_qua:
        print(f"Giữ nguyên {bo_qua} tệp trong bản sao không thuộc gói người bán (bài tự học, điều khoản, tệp chạy…) — không lùi dữ liệu.", flush=True)
    for rel in tep_moi:
        if duoc_thay(rel) and not os.path.exists(os.path.join(sl, rel)):
            _xoa_tep(os.path.join(SKILL, rel))


def _goi_khop():
    """mọi tệp người bán trong TEP-GOI.json đang dùng có mặt và đúng mã băm → True (gói nhất quán, dù là bản cũ hay bản mới)"""
    try:
        tep = _doc_json(os.path.join(SKILL, "TEP-GOI.json"))["tep"]
        return isinstance(tep, dict) and bool(tep) and all(
            os.path.isfile(os.path.join(SKILL, rel)) and _sha_tep(os.path.join(SKILL, rel)) == h
            for rel, h in tep.items() if duoc_thay(rel))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False


def phuc_hoi(im_lang=False):
    """còn cờ .dang-cap-nhat.json (máy tắt / tiến trình bị giết giữa lúc thay tệp) → quay về bản sao trước đó rồi xoá cờ.
    → True nếu đã khôi phục, False nếu không có gì phải làm. Không khôi phục được → LoiCapNhat.
    C-18 vòng 3: thứ tự dọn = khôi phục → XOÁ CỜ → bỏ bản sao (đổi tên rồi rmtree). Cờ đánh dấu `xong` (lần cài đã thay xong mọi tệp
    nhưng chưa xoá được cờ) → chỉ dọn cờ, không lùi. Cờ còn mà mất bản sao (bản cũ dọn sai thứ tự) → gói khớp TEP-GOI thì dọn cờ,
    không khoá bộ cập nhật mãi."""
    if not os.path.exists(CO):
        if not im_lang:
            print("Không có lần cập nhật dở nào.")
        return False
    try:
        co = _doc_json(CO)
        if not isinstance(co, dict):
            raise ValueError("cờ không phải object")
    except (OSError, ValueError) as e:
        raise LoiCapNhat(f"cờ cập nhật dở {CO} bị hỏng ({type(e).__name__}) — chạy `cap_nhat.py lui` để quay về bản trước, "
                         "hoặc cài lại từ link chính chủ.")
    tu, len_ = co.get("tu", "?"), co.get("len", "?")
    if co.get("xong"):
        try:
            _xoa_co()
        except OSError as e:
            raise LoiCapNhat(f"lần cập nhật {tu} → {len_} đã xong nhưng chưa xoá được cờ {CO} ({type(e).__name__}) — đóng phần mềm "
                             "diệt virus rồi chạy lại `cap_nhat.py phuc-hoi`.")
        if not im_lang:
            print(f"Lần cập nhật {tu} → {len_} đã xong từ trước — đã dọn cờ còn sót.")
        return False
    sl = os.path.join(CU, str(co.get("ban_sao") or ""))
    if not co.get("ban_sao") or not os.path.isdir(sl):
        if _goi_khop():                                      # gói đang nhất quán (đã khôi phục xong / đã cài xong) — chỉ còn cờ thừa
            try:
                _xoa_co()
            except OSError as e:
                raise LoiCapNhat(f"chưa xoá được cờ {CO} ({type(e).__name__}) — đóng phần mềm diệt virus rồi chạy lại `cap_nhat.py phuc-hoi`.")
            print(f"Cờ cập nhật {tu} → {len_} còn sót nhưng gói bản {hien_tai()} đang nguyên vẹn — đã dọn cờ.", flush=True)
            return False
        raise LoiCapNhat(f"lần cập nhật {tu} → {len_} bị ngắt giữa chừng nhưng không còn bản sao để quay về — "
                         "cài lại từ link chính chủ (hồ sơ, bài học, cấu hình vẫn giữ nguyên).")
    print((f"Lần quay về {tu} → {len_} bị ngắt giữa chừng — đang làm nốt…" if co.get("lui") else
           f"Lần cập nhật {tu} → {len_} bị ngắt giữa chừng — đang quay về bản {tu}…"), flush=True)
    try:
        _khoi_phuc(sl, co.get("tep_moi") or [])
        _xoa_co()                                            # cờ TRƯỚC, bản sao SAU (C-18 vòng 3)
    except OSError as e:
        raise LoiCapNhat(f"quay về chưa xong ({type(e).__name__}: {e}) — bản sao vẫn còn; đóng Studio/phần mềm diệt virus rồi chạy lại "
                         "`cap_nhat.py phuc-hoi`.")
    _bo_ban_sao(sl)
    print(f"ĐÃ KHÔI PHỤC bản {hien_tai()} (lần cập nhật dở đã được gỡ).", flush=True)
    _bao_loi(f"lần cập nhật {tu} → {len_} bị ngắt giữa chừng — đã tự khôi phục", "phuc-hoi")
    return True


def _sao_luu(rels, ten):
    """sao lưu ĐÚNG các tệp sắp bị thay/gỡ vào .ban-cu/<ten> (làm ở thư mục ẩn .dang-sao-* rồi đổi tên → bản sao dở không bao giờ
    bị `lui` dùng nhầm). → đường dẫn bản sao"""
    os.makedirs(CU, exist_ok=True)
    tam = os.path.join(CU, ".dang-sao-" + ten)
    shutil.rmtree(tam, ignore_errors=True)
    try:
        os.makedirs(tam, exist_ok=True)
        for rel in rels:
            p = os.path.join(SKILL, rel)
            if os.path.isfile(p):
                os.makedirs(os.path.dirname(os.path.join(tam, rel)), exist_ok=True)
                shutil.copy2(p, os.path.join(tam, rel))
        sl = os.path.join(CU, ten)
        os.replace(tam, sl)
        return sl
    except BaseException:
        shutil.rmtree(tam, ignore_errors=True)
        raise


def _cai_giao_dich(goi, ds, cu_ds, moi_v):
    """thay lớp người bán từ thư mục giải nén `goi`. Hỏng ở bất kỳ bước nào → tự quay về bản trước. → (thay, gỡ, bản sao)"""
    tep_moi = [rel for rel in list(ds["tep"]) + ["TEP-GOI.json"] if duoc_thay(rel)]
    thieu = [rel for rel in tep_moi if not os.path.isfile(os.path.join(goi, rel))]
    if thieu:
        raise LoiCapNhat(f"gói thiếu {len(thieu)} tệp có trong TEP-GOI.json (vd {thieu[0]}) — không cài, báo người bán.")
    bo = [rel for rel in cu_ds if rel not in ds["tep"] and duoc_thay(rel) and os.path.exists(os.path.join(SKILL, rel))]
    # 1) sao lưu đúng các tệp sẽ bị thay hoặc gỡ (không chép dữ liệu người dùng vào bản sao — lui không bao giờ đè dữ liệu mới hơn)
    try:
        sl = _sao_luu(sorted(set(tep_moi) | set(bo)), f"{hien_tai()}-{time.strftime('%Y%m%d-%H%M%S')}")
    except OSError as e:
        raise LoiCapNhat(f"chưa sao lưu được bản đang dùng ({type(e).__name__}: {e})"
                         + (" — ổ đầy, dọn ổ rồi cập nhật lại" if getattr(e, "errno", None) == errno.ENOSPC else "") + "; chưa thay tệp nào.")
    # 2) cờ "đang thay tệp" — máy tắt giữa chừng thì lần sau thấy cờ và quay về
    _ghi_json(CO, {"tu": hien_tai(), "len": moi_v, "ban_sao": os.path.basename(sl), "tep_moi": tep_moi, "luc": time.time()})
    thay = 0
    try:
        for rel in tep_moi:                                  # TEP-GOI.json cuối cùng: tới đây mọi tệp đã đúng bản mới
            _thay_tep(os.path.join(goi, rel), os.path.join(SKILL, rel)); thay += 1
        for rel in bo:                                       # 3) bỏ file người bán đã gỡ khỏi bản mới (chỉ file từng thuộc gói cũ)
            _xoa_tep(os.path.join(SKILL, rel))
    except BaseException as e:
        ly_do = f"{type(e).__name__}: {e}"
        try:
            _khoi_phuc(sl, tep_moi)
            _xoa_co()                                        # cờ TRƯỚC, bản sao SAU (C-18 vòng 3)
            _bo_ban_sao(sl)
        except Exception as e2:
            raise LoiCapNhat(f"cài hỏng giữa chừng ({ly_do}) và CHƯA quay về được ({type(e2).__name__}: {e2}). "
                             "Đóng Studio/phần mềm diệt virus rồi chạy `cap_nhat.py phuc-hoi`.")
        if not isinstance(e, Exception):                     # KeyboardInterrupt / SystemExit: đã quay về, để nó đi tiếp
            raise
        hint = (" — ổ đầy, dọn ổ rồi cập nhật lại" if getattr(e, "errno", None) == errno.ENOSPC else
                " — có tệp đang bị chương trình khác giữ (phần mềm diệt virus, Studio cũ); thử lại sau ít phút" if isinstance(e, PermissionError) else "")
        raise LoiCapNhat(f"cài hỏng giữa chừng ({ly_do}){hint}. ĐÃ TỰ QUAY VỀ bản {hien_tai()} — Studio dùng tiếp bình thường.")
    try:
        _xoa_co()
    except OSError as e:
        # mọi tệp đã là bản mới; cờ còn lại mà không đánh dấu thì lần sau phuc_hoi LÙI NHẦM bản vừa cài → ghi đè cờ bằng `xong`
        try:
            _ghi_json(CO, {"tu": hien_tai(), "len": moi_v, "ban_sao": os.path.basename(sl), "tep_moi": tep_moi, "luc": time.time(), "xong": True})
            print(f"Cảnh báo: chưa xoá được cờ cập nhật ({type(e).__name__}) — đã đánh dấu 'xong', lần sau tự dọn.", flush=True)
        except OSError as e2:
            raise LoiCapNhat(f"đã thay xong mọi tệp lên {moi_v} nhưng không xoá / đánh dấu được cờ {CO} ({type(e2).__name__}). "
                             "XOÁ TAY tệp này rồi mở lại Studio — đừng chạy `phuc-hoi` (sẽ quay về bản cũ).")
    return thay, bo, sl


def _sua_ban_do_kho(toi_da=120):
    """C-28 (1.2.23): bản đồ kho lập bằng luật phân loại cũ (Windows: nhạc kho sạch bị xếp thành SFX) → chạy `ban_do_kho.py
    lap-neu-cu --chi-sua` của BẢN VỪA CÀI (nhanh: chỉ xếp loại lại từ đường dẫn; đã mới / chưa có bản đồ → không làm gì). Có trần
    giờ; lỗi chỉ báo — không bao giờ làm hỏng lần cập nhật đã xong."""
    p = os.path.join(SKILL, "scripts", "ban_do_kho.py")
    if not os.path.isfile(p):
        return None
    try:
        r = subprocess.run([sys.executable, p, "lap-neu-cu", "--chi-sua"], capture_output=True, timeout=toi_da, cwd=SKILL,
                           env=dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8"),
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0)
        dong = [d for d in (r.stdout + r.stderr).decode("utf-8", "replace").strip().splitlines() if d.strip()]
        if r.returncode == 0:
            print("Bản đồ kho: " + (dong[-1] if dong else "xong"), flush=True)
            return True
        print(f"Cảnh báo: chưa xếp lại được bản đồ kho ({dong[-1][:200] if dong else f'mã {r.returncode}'}) — Studio vẫn đã lên "
              "bản mới; mở Studio bấm «Tự sửa tất cả» để lập lại kho.", flush=True)
    except subprocess.TimeoutExpired:
        print(f"Cảnh báo: xếp lại bản đồ kho quá {toi_da} giây — đã dừng; Studio vẫn đã lên bản mới, «Tự sửa tất cả» sẽ làm nốt.", flush=True)
    except OSError as e:
        print(f"Cảnh báo: không chạy được bước xếp lại bản đồ kho ({type(e).__name__}) — Studio vẫn đã lên bản mới.", flush=True)
    return False


def cai(nguon_zip=None):
    _can_khoa()                                          # T2-07: một lượt mỗi lúc — lượt sau không xoá thư mục tạm của lượt trước
    phuc_hoi(im_lang=True)                               # C-18: lần trước bị ngắt giữa chừng → quay về trước khi cài
    goc_tam = _goc_tam()
    z_tai = None
    if nguon_zip:
        if not os.path.exists(nguon_zip):
            sys.exit(f"Không thấy file {nguon_zip}")
        ck = nguon_zip + ".chuky.json"          # người bán gửi kèm file chữ ký
        if not os.path.exists(ck):
            sys.exit(f"DỪNG: thiếu file chữ ký {os.path.basename(ck)} đi kèm — không cài gói không rõ nguồn.")
        moi = _doc_json(ck)
        _don_tam(goc_tam, giu=[os.path.join(goc_tam, d) for d in os.listdir(goc_tam) if d.endswith((".zip", ".zip.part"))])
    else:
        moi = kiem()
        if not moi:
            return 0
        z_tai = _tai_goi(moi)
    if not kiem_ky(moi):
        sys.exit("DỪNG: chữ ký bản cập nhật không hợp lệ — không cài.")
    with tempfile.TemporaryDirectory(dir=goc_tam) as td:
        z = z_tai or os.path.join(td, "goi.zip")
        if nguon_zip:
            shutil.copy(nguon_zip, z)
        if _sha_tep(z) != moi["sha256"]:
            sys.exit("DỪNG: file gói không khớp mã kiểm tra trong chữ ký — không cài.")
        print("ĐANG CÀI…", flush=True)
        with zipfile.ZipFile(z) as zf:
            can = sum(i.file_size for i in zf.infolist())
            trong = _o_trong(td)
            if trong is not None and trong < can + 20e6:
                raise LoiCapNhat(f"ổ chứa {goc_tam} chỉ còn {_mb(trong)} MB — cần {_mb(can + 20e6)} MB để giải nén gói. Dọn ổ rồi cập nhật lại.")
            zf.extractall(td)
        goi = os.path.join(td, "tro-ly-edit-video")
        ds = _doc_json(os.path.join(goi, "TEP-GOI.json"))
        moi_v = ds["phien_ban"]
        if ver(moi_v) <= ver(hien_tai()) and "--ep" not in sys.argv:
            print(f"Gói {moi_v} không mới hơn bản đang dùng {hien_tai()} — bỏ qua (thêm --ep để cài đè).")
            return 0
        cu_ds = {}
        p_cu = os.path.join(SKILL, "TEP-GOI.json")
        if os.path.exists(p_cu):
            try:
                cu_ds = _doc_json(p_cu)["tep"]
            except (OSError, ValueError, KeyError) as e:
                print(f"Cảnh báo: TEP-GOI.json đang dùng hỏng ({type(e).__name__}) — không gỡ được tệp cũ thừa, vẫn cài.", flush=True)
        trong = _o_trong(SKILL)
        can = sum(os.path.getsize(os.path.join(goi, rel)) for rel in ds["tep"] if duoc_thay(rel) and os.path.isfile(os.path.join(goi, rel)))
        if trong is not None and trong < 2 * can + 20e6:
            raise LoiCapNhat(f"ổ chứa Studio chỉ còn {_mb(trong)} MB — cần khoảng {_mb(2 * can + 20e6)} MB (sao lưu bản cũ + tệp mới). "
                             "Dọn ổ rồi cập nhật lại; chưa thay tệp nào.")
        thay, bo, sl = _cai_giao_dich(goi, ds, cu_ds, moi_v)
        # 4) skill tải video đi kèm (nếu có) — ngoài giao dịch chính; lỗi thì báo, Studio vẫn đã lên bản mới
        tv = os.path.join(td, "tai-video-kenh")
        if os.path.isdir(tv):
            try:
                shutil.copytree(tv, os.path.join(os.path.dirname(SKILL), "tai-video-kenh"), dirs_exist_ok=True)
            except OSError as e:
                print(f"Cảnh báo: chưa cập nhật được skill tải video đi kèm ({type(e).__name__}: {e}) — Studio vẫn đã lên bản mới.", flush=True)
    if z_tai:
        try:
            os.remove(z_tai)
        except OSError:
            pass
    n_cu = don_ban_cu(giu=1)                             # 1.2.21: chỉ giữ bản sao mới nhất trong .ban-cu/
    print(f"ĐÃ CẬP NHẬT lên {moi_v}: thay {thay} file, gỡ {len(bo)} file cũ. Bản trước lưu ở {sl}" + (f" (đã xoá {n_cu} bản sao cũ hơn)" if n_cu else ""))
    print("Hồ sơ, bài tự học, cấu hình máy: giữ nguyên. Nếu bản mới cần gói Python mới: chạy lại scripts/cai_dat.py")
    _sua_ban_do_kho()                                    # C-28: kho.json cũ (nhạc bị xếp thành SFX trên Windows) → xếp lại
    return 0


def lui():
    _can_khoa()
    if phuc_hoi(im_lang=True):                           # lần cài dở vừa được gỡ — đó đã là "quay về bản trước"
        return
    ds = _ds_ban_sao()
    if not ds:
        sys.exit("Chưa có bản sao nào để quay lại.")
    sl = os.path.join(CU, ds[-1])                        # R1: cùng thứ tự với don_ban_cu (số phiên bản, không phải chuỗi)
    p_moi = os.path.join(SKILL, "TEP-GOI.json")
    try:
        moi = _doc_json(p_moi)["tep"] if os.path.exists(p_moi) else {}     # đọc TRƯỚC khi chép đè bằng bản cũ
    except (OSError, ValueError, KeyError):
        moi = {}
    # C-18 vòng 3: `lui` cũng có cờ — máy tắt giữa lúc chép lại thì lần sau phuc_hoi làm nốt (đưa về đúng bản sao rồi bỏ bản sao)
    v_sao = ds[-1].partition("-")[0]
    try:
        _ghi_json(CO, {"tu": hien_tai(), "len": v_sao, "ban_sao": ds[-1], "tep_moi": [r.replace(os.sep, "/") for r in moi],
                       "luc": time.time(), "lui": True})
    except OSError as e:
        raise LoiCapNhat(f"chưa ghi được cờ quay về ({type(e).__name__}: {e}) — chưa đổi tệp nào; dọn ổ / đóng phần mềm diệt virus rồi chạy lại.")
    try:
        _khoi_phuc(sl, moi)
        _xoa_co()                                            # cờ TRƯỚC, bản sao SAU
    except OSError as e:
        raise LoiCapNhat(f"quay về chưa xong ({type(e).__name__}: {e}) — bản sao vẫn còn; đóng Studio/phần mềm diệt virus rồi chạy lại `cap_nhat.py phuc-hoi`.")
    _bo_ban_sao(sl)
    print(f"Đã quay về bản {hien_tai()}.")


if __name__ == "__main__":
    a = sys.argv[1:]
    try:
        if not a or a[0] == "kiem":
            kiem("--im-lang" in a)
        elif a[0] == "tai":
            sys.exit(tai())
        elif a[0] == "cai":
            sys.exit(cai(a[1] if len(a) > 1 and not a[1].startswith("--") else None))
        elif a[0] == "lui":
            lui()
        elif a[0] == "phuc-hoi":
            _can_khoa()
            phuc_hoi()
    except LoiCapNhat as e:
        _bao_loi(f"DỪNG: {e}", a[0] if a else "kiem")
        print(f"DỪNG: {e}", flush=True)
        sys.exit(1)
    except SystemExit as e:                          # sys.exit("DỪNG: …") (chữ ký sai, gói không khớp mã kiểm tra) — báo rồi thoát như cũ
        if isinstance(e.code, str) and e.code.startswith("DỪNG"):
            _bao_loi(e.code, a[0] if a else "kiem")
        raise
    except Exception as e:                           # lỗi lạ: báo (kèm traceback đã làm sạch) rồi để Python in như cũ
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import bao_loi
            bao_loi.ghi_ngoai_le("cap_nhat", e, buoc=f"cap_nhat {a[0] if a else 'kiem'}")
        except Exception:
            pass
        raise
