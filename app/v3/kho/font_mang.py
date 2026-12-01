# -*- coding: utf-8 -*-
"""Tải font theo TÊN HỌ từ Google Fonts (giấy phép mở OFL/Apache) vào kho-them/google-fonts của dữ liệu Studio rồi lập chỉ mục
CHỈ các tệp vừa tải (lap.lap_tep → upsert csdl; 1.2.21 — trước: lập lại cả kho giữa lúc dựng).
Máy chỉ là chân tay: AI/người dùng gọi tên họ (vd "Montserrat", "Playfair Display"), máy mang về đủ độ đậm/nghiêng và trả id kho.

  tai(ho, dam=None, nghieng=None, log=print) → [đường dẫn .ttf]   (dam: [300, 800] hoặc None = cả dải; nghieng: None=cả hai)
  co_mang() → bool
  python v3/kho/font_mang.py "Montserrat" [--dam 300,800] [--nghieng]
1.2.23:
  K-05  co_mang hỏi HTTPS qua urllib (theo HTTPS_PROXY / proxy hệ thống) thay vì mở socket thẳng cổng 443 — máy chỉ ra mạng qua proxy
        vẫn tải được; nhớ kết quả "không mạng" NHO_KHONG_MANG giây; lý do (không mạng / chứng chỉ proxy / không có họ font) ghi vào log
        (cong_thuc đưa log làm lý do may_sua/canh_bao).
  K-06  cả lần tải có TỔNG thời hạn (HAN_TONG_GIAY); lỗi MẠNG ở bước css → dừng ngay (chỉ HTTP 400 "không có độ đậm đó" mới thử bộ đậm
        khác); tệp ghi qua tệp tạm + os.replace (việc khác chạy song song không đọc tệp dở), kiểm chữ ký TTF/OTF (proxy trả trang HTML
        thay tệp font → bỏ, báo rõ). Lỗi GHI tệp (ổ đầy / tệp bị khoá / không có quyền) báo đúng nguyên nhân, KHÔNG gán là lỗi mạng;
        ổ đầy → dừng tải các tệp còn lại.
        Vòng 3: thân phản hồi đọc THEO KHÚC (`_doc_han`) — mỗi khúc kiểm tổng thời hạn và đặt lại thời hạn socket theo thời gian còn lại,
        nên mạng NHỎ GIỌT (wifi yếu / 3G: mỗi gói về kịp thời hạn một lần đọc) không còn kéo một tệp vượt tổng thời hạn; tệp dở bỏ, báo
        "quá N s". Tệp đích đã do việc khác ghi đủ mà os.replace bị khoá → nhận tệp có sẵn (không báo lỗi oan)."""
import errno, http.client, os, re, sys, json, time, urllib.request, urllib.parse, urllib.error
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung

UA = "curl/8.0"          # UA cũ → Google trả TTF TRỌN (không woff2, không cắt subset unicode-range) — cần để đủ dấu Việt
GOC = os.path.join(chung.duong("du_lieu"), "kho-them", "google-fonts")
_DAM_MAC = [100, 200, 300, 400, 500, 600, 700, 800, 900]
URL_KIEM = "https://fonts.googleapis.com/css2?family=Roboto"
NHO_KHONG_MANG = 180.0   # K-05: "không mạng" nhớ 3 phút — 40 lớp chữ / nhiều việc không hỏi mạng lặp lại
HAN_TONG_GIAY = 60.0     # K-06: tổng thời hạn một lần tải (css + mọi tệp) — mạng chậm không treo bước dựng nhiều phút
HAN_MOT_LAN = 15.0       # thời hạn một yêu cầu (bị cắt bớt theo thời gian còn lại của tổng thời hạn)
KHUC_DOC = 16384         # K-06 vòng 3: đọc thân phản hồi theo khúc, kiểm tổng thời hạn sau mỗi khúc
TOI_DA_TEP = 64 * 1024 * 1024   # một tệp font / trang css lớn hơn thế này = máy chủ/proxy trả thứ khác → bỏ (không đọc vô hạn vào RAM)
_MANG = {}               # {"kq": bool, "luc": epoch, "ly_do": str}
_CHU_KY_FONT = (b"\x00\x01\x00\x00", b"OTTO", b"true", b"ttcf", b"typ1")


def _ly_do_mang(ex):
    s = f"{type(ex).__name__}: {getattr(ex, 'reason', ex)}"
    if "CERTIFICATE" in s.upper() or "SSL" in s.upper():
        return f"lỗi chứng chỉ HTTPS (proxy/tường lửa công ty chặn?) — {s[:120]}"
    if "timed out" in s.lower() or isinstance(ex, TimeoutError):
        return f"mạng quá chậm / không phản hồi — {s[:120]}"
    return f"không kết nối được Google Fonts (máy offline / tường lửa / proxy) — {s[:120]}"


def co_mang(timeout=5.0):
    """có đường HTTPS tới Google Fonts không — qua urllib (tôn trọng HTTPS_PROXY và proxy hệ thống Windows/macOS). Máy chủ trả mã HTTP bất kỳ
    = có đường. Kết quả "không" nhớ NHO_KHONG_MANG giây (lý do ở ly_do_khong_mang())."""
    c = _MANG.get("kq")
    if c is False and time.time() - _MANG.get("luc", 0) < NHO_KHONG_MANG:
        return False
    try:
        r = urllib.request.urlopen(urllib.request.Request(URL_KIEM, method="HEAD", headers={"User-Agent": UA}), timeout=timeout)
        r.close()
        kq, ly = True, ""
    except urllib.error.HTTPError:
        kq, ly = True, ""                                # máy chủ đã trả lời (vd 405/400) → có mạng
    except Exception as ex:
        kq, ly = False, _ly_do_mang(ex)
    _MANG.update(kq=kq, luc=time.time(), ly_do=ly)
    return kq


def ly_do_khong_mang():
    return _MANG.get("ly_do") or ""


def _loi_ghi(ex, thu):
    """K-06: lỗi GHI tệp font (không phải lỗi mạng) → (o_day: bool, câu báo). o_day=True: ổ đầy, tệp sau cũng không ghi được → dừng."""
    en, wn = getattr(ex, "errno", None), getattr(ex, "winerror", None)
    # nguyên nhân đặt CUỐI câu: cong_thuc lấy 200 ký tự cuối nhật ký làm lý do báo AI
    s = f"{type(ex).__name__}: {ex}"[:90]
    goc = f"không ghi được tệp font vào {thu} ({s})"
    if en == errno.ENOSPC or wn in (39, 112) or (hasattr(errno, "EDQUOT") and en == errno.EDQUOT):
        return True, f"{goc} — ổ đĩa đầy, cần dọn bớt ổ đĩa (không phải lỗi mạng)"
    if en == getattr(errno, "EROFS", -1):
        return False, f"{goc} — ổ đĩa chỉ đọc (không phải lỗi mạng)"
    if isinstance(ex, PermissionError) or en in (errno.EACCES, errno.EPERM) or wn in (5, 32, 33):
        return False, f"{goc} — tệp đang bị khoá (phần mềm diệt virus / việc khác đang mở) hoặc thư mục không cho ghi (không phải lỗi mạng)"
    return False, f"{goc} — lỗi ghi ổ đĩa (không phải lỗi mạng)"


class _HetHan(Exception):
    pass


def _con_lai(han):
    c = han - time.time()
    if c <= 0.5:
        raise _HetHan()
    return min(HAN_MOT_LAN, c)


def _dat_han_socket(r, giay):
    """đặt lại thời hạn đọc của socket bên dưới phản hồi urllib (http và https) — không truy cập được thì thôi (vẫn còn kiểm tổng
    thời hạn giữa các khúc; một lần đọc khi đó tối đa bằng thời hạn lúc mở)"""
    try:
        sk = getattr(getattr(r, "fp", None), "raw", None)
        sk = getattr(sk, "_sock", None)
        if sk is not None:
            sk.settimeout(max(0.05, giay))
    except Exception:
        pass


def _doc_han(url, han):
    """K-06 vòng 3: GET `url` rồi đọc thân THEO KHÚC (read1 — trả ngay phần đã về, không chờ đủ khúc); trước mỗi khúc kiểm tổng thời hạn
    `han` (epoch) và đặt thời hạn socket = min(HAN_MOT_LAN, thời gian còn lại). Quá hạn → _HetHan (bỏ phần dở). Mạng nhỏ giọt không còn
    kéo một lần đọc vượt tổng thời hạn (trước: `.read()` một lèo — mỗi gói về kịp thời hạn recv nên chạy tới hết tệp).
    → bytes. Lỗi HTTP/mạng đi lên như urlopen."""
    r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=_con_lai(han))
    try:
        doc1 = getattr(r, "read1", None)
        if doc1 is None:                                  # đối tượng phản hồi không phải http.client (bộ thử / trình mở khác) → đọc một lần
            _con_lai(han)
            return r.read()
        phan, tong = [], 0
        while True:
            _dat_han_socket(r, _con_lai(han))
            k = doc1(KHUC_DOC)
            if not k:
                break
            phan.append(k)
            tong += len(k)
            if tong > TOI_DA_TEP:
                raise ValueError(f"phản hồi lớn hơn {TOI_DA_TEP // (1024 * 1024)} MB — không phải tệp font / css")
        return b"".join(phan)
    finally:
        try:
            r.close()
        except Exception:
            pass


def _css(ho, dam, nghieng, han=None, log=None, han_giay=None):
    """CSS @font-face từ API css2. Thử dải biến thiên / bộ đậm (API trả 400 nếu họ không có độ đậm đó — trả nhanh); lỗi MẠNG → dừng
    ngay (thử URL khác cũng vô ích). → (css | "", lý do khi rỗng)"""
    han = han or time.time() + HAN_TONG_GIAY
    ten = urllib.parse.quote(ho.strip())
    ital = [0, 1] if nghieng is None else ([1] if nghieng else [0])
    thu = []
    if dam is not None:
        thu.append("ital,wght@" + ";".join(f"{i},{w}" for i in ital for w in dam))
    thu.append("ital,wght@" + ";".join(f"{i},100..900" for i in ital))          # họ biến thiên: một yêu cầu đủ cả dải
    for bo in (_DAM_MAC, [300, 400, 500, 600, 700, 800, 900], [400, 500, 600, 700, 800, 900], [400, 700, 900], [400, 700], [700], [400]):
        thu.append("ital,wght@" + ";".join(f"{i},{w}" for i in ital for w in bo))
    thu.append("ital@" + ";".join(str(i) for i in ital))
    thu.append("")
    ma_400 = 0
    for axis in thu:
        url = f"https://fonts.googleapis.com/css2?family={ten}" + (":" + axis if axis else "")
        try:
            return _doc_han(url, han).decode("utf-8", "replace"), ""
        except urllib.error.HTTPError as ex:
            if ex.code in (400, 404):
                ma_400 += 1
                continue                                  # họ không có bộ đậm/nghiêng này → thử bộ khác
            return "", f"Google Fonts trả lỗi HTTP {ex.code}"
        except _HetHan:
            return "", f"quá {(han_giay or HAN_TONG_GIAY):.0f} s chưa lấy được danh sách tệp font (mạng chậm)"
        except ValueError as ex:                          # phản hồi quá lớn — proxy / cổng đăng nhập trả trang khác, không phải lỗi mạng
            return "", f"máy chủ/proxy trả dữ liệu lạ thay danh sách font — {ex}"
        except Exception as ex:
            _MANG.update(kq=False, luc=time.time(), ly_do=_ly_do_mang(ex))
            return "", _ly_do_mang(ex)
    return "", (f"Google Fonts không có họ `{ho}`" if ma_400 else "Google Fonts không trả danh sách tệp")


def _khoi(css):
    """→ [{style, weight, url}] từ các khối @font-face (chỉ lấy latin / latin-ext hoặc khối không ghi subset)"""
    ra = []
    for khoi in re.findall(r"(/\*\s*([\w-]+)\s*\*/\s*)?@font-face\s*\{(.*?)\}", css, re.S):
        subset, than = khoi[1], khoi[2]
        if subset and subset not in ("latin", "latin-ext", "vietnamese"):
            continue
        st = re.search(r"font-style:\s*(\w+)", than); wt = re.search(r"font-weight:\s*([\d ]+)", than); u = re.search(r"url\(([^)]+)\)", than)
        if not u:
            continue
        ra.append({"style": st.group(1) if st else "normal", "weight": (wt.group(1).strip() if wt else "400").replace(" ", "-"), "url": u.group(1).strip("'\""), "subset": subset or ""})
    # cùng style+weight: ưu tiên vietnamese > latin-ext > latin (đủ dấu)
    uu = {"vietnamese": 0, "latin-ext": 1, "latin": 2, "": 3}
    tot = {}
    for k in ra:
        kk = (k["style"], k["weight"])
        if kk not in tot or uu.get(k["subset"], 9) < uu.get(tot[kk]["subset"], 9):
            tot[kk] = k
    return list(tot.values())


def la_tep_font(d):
    return isinstance(d, (bytes, bytearray)) and len(d) >= 1000 and bytes(d[:4]) in _CHU_KY_FONT


def _ghi_nguyen_tu(p, d):
    """K-06: tệp tạm riêng tiến trình + os.replace — việc khác thấy tệp cũ hoặc tệp đủ, không bao giờ thấy tệp đang ghi dở"""
    tmp = f"{p}.{os.getpid()}.tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(d)
        for lan in range(10):
            try:
                os.replace(tmp, p)
                return
            except PermissionError:                        # Windows: tệp đích đang bị fontTools/skia của việc khác mở
                if lan == 9:
                    raise
                time.sleep(0.1 * (lan + 1))
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _tep_tot(p):
    try:
        if os.path.getsize(p) <= 1000:
            return False
        with open(p, "rb") as f:
            return f.read(4) in _CHU_KY_FONT
    except OSError:
        return False


def tai(ho, dam=None, nghieng=None, log=print, lap_chi_muc=True, han_giay=None):
    """→ [đường .ttf đã có trên máy]. Không tải được → [] và log nêu LÝ DO (cong_thuc dùng làm lý do báo AI). han_giay: tổng thời hạn."""
    ho = re.sub(r"\s+", " ", str(ho or "")).strip()
    if not ho:
        return []
    if not co_mang():
        log(f"  Google Fonts: {ly_do_khong_mang() or 'không có mạng'}")
        return []
    han = time.time() + float(han_giay or HAN_TONG_GIAY)
    css, ly = _css(ho, dam, nghieng, han=han, log=log, han_giay=han_giay)
    ds = _khoi(css)
    if not ds:
        log(f"  Google Fonts: {ly or f'không có họ `{ho}`'}")
        return []
    thu = os.path.join(GOC, re.sub(r"[^A-Za-z0-9]+", "", ho) or "font")
    try:
        os.makedirs(thu, exist_ok=True)
    except OSError as ex:
        log(f"  Google Fonts: {_loi_ghi(ex, thu)[1]}")
        return []
    ra, loi = [], []
    for k in ds:
        ten = f"{re.sub(r'[^A-Za-z0-9]+', '', ho)}-{k['weight']}{'-Italic' if k['style'] == 'italic' else ''}.ttf"
        p = os.path.join(thu, ten)
        if not _tep_tot(p):
            try:                                           # bước MẠNG: tải tệp
                d = _doc_han(k["url"], han)
            except (_HetHan, TimeoutError) as ex:
                if isinstance(ex, _HetHan) or time.time() >= han - 0.5:
                    loi.append(f"quá {float(han_giay or HAN_TONG_GIAY):.0f} s — còn {len(ds) - len(ra) - len(loi)} tệp chưa tải, lần sau tải tiếp")
                    break
                loi.append(f"{ten}: {_ly_do_mang(ex)}")
                continue
            except (urllib.error.URLError, OSError, http.client.HTTPException) as ex:
                loi.append(f"{ten}: {_ly_do_mang(ex)}")
                continue
            except ValueError as ex:
                loi.append(f"{ten}: máy chủ/proxy trả dữ liệu không phải tệp font — {ex}")
                continue
            except Exception as ex:
                loi.append(f"{ten}: lỗi bất ngờ khi tải — {type(ex).__name__}: {ex}")
                continue
            if not la_tep_font(d):
                loi.append(f"{ten}: máy chủ/proxy trả dữ liệu không phải tệp font ({len(d)} byte)")
                continue
            try:                                           # bước ĐĨA: ghi tệp — lỗi ở đây KHÔNG phải lỗi mạng
                _ghi_nguyen_tu(p, d)
            except OSError as ex:
                if _tep_tot(p):                            # việc khác vừa ghi đủ tệp này (đích bị khoá lúc thay) → dùng tệp có sẵn
                    log(f"  Google Fonts: {ten} đã có (việc khác vừa tải xong) — dùng tệp đó")
                    ra.append(p)
                    continue
                o_day, cau = _loi_ghi(ex, thu)
                loi.append(f"{ten}: {cau}")
                if o_day:
                    con = len(ds) - len(ra) - len(loi)
                    if con > 0:
                        loi.append(f"dừng tải {con} tệp còn lại vì ổ đĩa đầy")
                    break
                continue
        ra.append(p)
    for l in loi:
        log(f"  Google Fonts: lỗi tải {l}")
    if ra:
        bien_thien = any("-" in k["weight"] for k in ds)
        log(f"  Google Fonts: {ho} → {len(ra)} tệp ({'biến thiên' if bien_thien else 'tĩnh'}) vào {thu}")
        if lap_chi_muc:
            try:
                from kho import lap as _lap
                ds_muc = _lap.lap_tep(ra, "google", GOC, xem_truoc_nhanh=False)
                log(f"  Kho: thêm {len(ds_muc)} mục font vào csdl (không lập lại cả kho)")
            except Exception as ex:
                log(f"  (lập chỉ mục font vừa tải lỗi: {ex})")
    return ra


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("ho"); ap.add_argument("--dam"); ap.add_argument("--nghieng", action="store_true")
    a = ap.parse_args()
    dam = [int(x) for x in a.dam.split(",")] if a.dam else None
    for p in tai(a.ho, dam, True if a.nghieng else None):
        print(p)
