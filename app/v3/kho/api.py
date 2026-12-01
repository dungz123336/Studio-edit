# -*- coding: utf-8 -*-
"""API kho — hàm thuần, không phụ thuộc framework. Server (http.server) gọi:

    status, mime, body, hdr = api.xu_ly_day_du(duong, query, headers)   # đủ: Range 206, Content-Length…
    status, mime, body      = api.xu_ly(duong, query, headers)          # gọn theo §10 (bỏ qua Range → 200 cả file)

body: bytes | generator (SSE / file stream). mime: Content-Type. hdr: dict header thêm (có thể rỗng).
query: dict {tên: giá trị} (đã urldecode) hoặc chuỗi query. headers: dict header request (chỉ dùng Range).

Đường:
  /api/kho/ds?loai=&q=&trang=&n=&sap=&cd=  danh sách (JSON) — loai có thể nhiều, cách nhau dấu phẩy; cd = lọc công dụng AI
  /api/kho/tim?loai=&q=&n=&cd=&khung=&nl=   tra THEO NGHĨA (đa dạng, gom biến thể) — như kho.tim.tim
  /api/kho/cong-dung?loai=                  nhãn công dụng AI phổ biến [[nhãn, số]] (bộ lọc UI)
  /api/kho/goi-video?du_an=[&lam=1]         gói kho của 1 dự án (doc/kho-video.json; lam=1 chọn lại)
  /api/kho/lay?id=                          1 mục (JSON)
  /api/kho/file?id=&kieu=goc|nghe|thu       file gốc (Range) · nghe thử (mp3) · xem thử (mp4 480p 4 s)
  /api/kho/nghe?id= · /api/kho/thu?id=      tắt của file?kieu=
  /api/kho/xem-truoc?id=                    ảnh xem trước (tạo lười), 404 nếu loại không có
  /api/kho/lap[?ep=1]                       SSE text/event-stream tiến độ (chạy thread, 1 lần một lúc); ?huy=1 → huỷ (JSON)
  /api/kho/thong-ke                         thống kê (JSON)
  /api/kho/hieu-ung[?sinh=1&ep=1]           danh sách hiệu ứng engine (JSON); sinh=1 dựng nếu thiếu
  /api/kho/hieu-ung/file?id=&kieu=mp4|json|jpg|png
"""
import os, sys, re, json, time, threading, queue, mimetypes
from urllib.parse import parse_qs
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung
from kho import tim, xem_truoc, hieu_ung

MIME = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".aac": "audio/aac", ".m4a": "audio/mp4", ".ogg": "audio/ogg", ".flac": "audio/flac",
        ".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm", ".mkv": "video/x-matroska",
        ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif",
        ".ttf": "font/ttf", ".otf": "font/otf", ".woff": "font/woff", ".woff2": "font/woff2", ".ttc": "font/collection",
        ".json": "application/json; charset=utf-8", ".cube": "text/plain; charset=utf-8", ".3dl": "text/plain; charset=utf-8",
        ".txt": "text/plain; charset=utf-8", ".pdf": "application/pdf", ".xmp": "application/xml", ".lrtemplate": "text/plain; charset=utf-8", ".dng": "image/x-adobe-dng"}
KHUC = 256 * 1024
_lap_khoa = threading.Lock()
_lap_dang = {"chay": False, "nghe": [],         # nghe: list[queue] các client SSE đang theo dõi
             "luong": None, "huy": None,        # 1.2.23 (T4-07): luồng lập + cờ huỷ (threading.Event)
             "bat_dau": 0.0, "luc_tien_do": 0.0, "ten": "", "i": 0, "n": 0}   # nhịp tim: lần báo tiến độ cuối
_xt_khoa = {}                                  # id → Lock (tránh 2 request cùng tạo 1 xem trước)
_xt_khoa_chinh = threading.Lock()


# ----------------------------------------------------------------------------- tiện ích
def _json(obj, status=200):
    return status, "application/json; charset=utf-8", json.dumps(obj, ensure_ascii=False).encode("utf-8"), {"Cache-Control": "no-store"}


def _loi(msg, status=400):
    return _json({"loi": msg}, status)


def _q(query):
    if isinstance(query, dict):
        return {k: (v[0] if isinstance(v, (list, tuple)) else v) for k, v in query.items()}
    return {k: v[0] for k, v in parse_qs(query or "", keep_blank_values=True).items()}


def _mime(p):
    return MIME.get(os.path.splitext(p)[1].lower()) or mimetypes.guess_type(p)[0] or "application/octet-stream"


def _doc_khuc(p, a, b):
    with open(p, "rb") as f:
        f.seek(a)
        con = b - a + 1
        while con > 0:
            d = f.read(min(KHUC, con))
            if not d:
                break
            con -= len(d)
            yield d


def _tra_file(p, headers=None, cache=True, tai_ten=None):
    """phục vụ file có Range → (status, mime, generator, hdr)"""
    if not p or not os.path.isfile(p):
        return _loi("không có file", 404)
    size = os.path.getsize(p)
    mime = _mime(p)
    hdr = {"Accept-Ranges": "bytes", "Cache-Control": "public, max-age=86400" if cache else "no-store",
           "Last-Modified": time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime(os.path.getmtime(p)))}
    if tai_ten:
        hdr["Content-Disposition"] = "inline; filename*=UTF-8''" + _url(tai_ten)
    rng = (headers or {}).get("Range") or (headers or {}).get("range")
    a, b = 0, size - 1
    status = 200
    if rng:
        m = re.match(r"bytes=(\d*)-(\d*)", rng.strip())
        if m:
            s1, s2 = m.group(1), m.group(2)
            if s1 == "" and s2:
                a = max(0, size - int(s2))
            else:
                a = int(s1 or 0)
                if s2:
                    b = min(size - 1, int(s2))
            if a > b or a >= size:
                return 416, "text/plain", b"", {"Content-Range": f"bytes */{size}"}
            status = 206
            hdr["Content-Range"] = f"bytes {a}-{b}/{size}"
    hdr["Content-Length"] = str(b - a + 1)
    if size == 0:
        return status, mime, b"", hdr
    return status, mime, _doc_khuc(p, a, b), hdr


def _url(s):
    from urllib.parse import quote
    return quote(s, safe="")


def _xem_truoc(muc, ep=False):
    """tạo lười, khoá theo id"""
    with _xt_khoa_chinh:
        k = _xt_khoa.setdefault(muc["id"], threading.Lock())
    with k:
        return xem_truoc.tao(muc, ep=ep)


# ----------------------------------------------------------------------------- làm nóng xem trước âm thanh ở nền
_nong = {"chay": False, "con": 0, "ly_do": "", "nghi_den": 0.0, "loi": 0, "loi_cuoi": ""}
CHO_NONG_TOI_DA = 600     # T4-14: chờ (RAM thấp / đang lập) quá ngần này giây → thôi vòng này, ghi lý do; lần /api/kho/ds sau chạy lại
NGHI_SAU_TAM_DUNG = 300   # T4-14: vừa tạm dừng thì không khởi động lại sớm hơn ngần này giây


def _nguong_ram_gb():
    """T4-14: ngưỡng RAM trống để làm nóng = 10 % tổng RAM, trong [0,5 ; 1,5] GB (Mac 8 GB hay báo free+inactive < 1,5 GB dù máy rảnh)"""
    try:
        return max(0.5, min(1.5, 0.10 * float(chung.ram_tong_gb())))
    except Exception:
        return 1.0


def lam_nong_am(so_luong=1):
    """sinh dần dạng sóng nhạc/sfx còn thiếu ở nền (1 luồng, nhường máy: nghỉ khi RAM trống thấp, nghỉ khi đang lập)
    để UI không phải chờ. Gọi nhiều lần vô hại (chỉ 1 vòng chạy một lúc); mục lỗi sẽ được thử lại ở lần gọi sau.
    1.2.21: cấu hình v3.kho.lam_nong = false → không chạy (máy yếu / kho lớn).
    1.2.23 (T4-14): chờ có trần CHO_NONG_TOI_DA — quá thì dừng vòng, ghi _nong['ly_do'] (thống kê hiện), cờ hạ; lần sau gọi lại được
    (sau NGHI_SAU_TAM_DUNG). Ngưỡng RAM theo tỉ lệ tổng RAM. Lỗi tạo xem trước được đếm + giữ câu cuối (không nuốt im)."""
    try:
        from kho import lich_su as _lsc
        if not _lsc.cau_hinh_kho().get("lam_nong", True):
            return
    except Exception as ex:
        _nong["loi_cuoi"] = f"không đọc được cấu hình kho: {type(ex).__name__}: {ex}"
    with _lap_khoa:
        if _nong["chay"] or time.time() < _nong.get("nghi_den", 0):
            return
        _nong.update(chay=True, ly_do="")

    def chay():
        try:
            d = os.path.join(chung.duong("kho_chi_muc"), "xem-truoc")
            thieu = [m for m in tim.tat_ca() if m["loai"] in ("nhac", "sfx") and not os.path.isfile(os.path.join(d, m["id"] + ".png"))]
            _nong["con"] = len(thieu)
            nguong = _nguong_ram_gb()
            for m in thieu:
                t_cho = time.time()
                while True:
                    dang_lap = _lap_dang["chay"]
                    ram = chung.ram_trong_gb()
                    if not dang_lap and ram >= nguong:
                        break
                    if time.time() - t_cho > CHO_NONG_TOI_DA:
                        _nong["ly_do"] = ("tạm dừng vì đang lập chỉ mục" if dang_lap else
                                          f"tạm dừng vì RAM trống thấp ({ram:.1f} GB < {nguong:.1f} GB)") + \
                                         f" — còn {_nong['con']} dạng sóng sẽ tạo lười khi xem"
                        _nong["nghi_den"] = time.time() + NGHI_SAU_TAM_DUNG
                        return
                    time.sleep(3)
                try:
                    _xem_truoc(m)
                except Exception as ex:
                    _nong["loi"] = _nong.get("loi", 0) + 1
                    _nong["loi_cuoi"] = f"{m.get('id')}: {type(ex).__name__}: {ex}"[:200]
                    time.sleep(1)
                _nong["con"] -= 1
                time.sleep(0.05)
        except Exception as ex:
            _nong["ly_do"] = f"làm nóng dừng vì lỗi: {type(ex).__name__}: {ex}"[:200]
            _nong["nghi_den"] = time.time() + NGHI_SAU_TAM_DUNG
        finally:
            with _lap_khoa:
                _nong["chay"] = False
    threading.Thread(target=chay, daemon=True, name="kho-lam-nong").start()


# ----------------------------------------------------------------------------- sinh hiệu ứng engine ở nền (T4-15)
CHO_HIEU_UNG_GIAY = 90    # request /api/kho/hieu-ung chờ lượt sinh tối đa ngần này giây rồi trả danh sách hiện có + "dang_sinh"
_hu = {"chay": False, "i": 0, "n": 0, "ten": "", "loi": "", "xong": None, "bat_dau": 0.0}


def sinh_hieu_ung_nen(ep=False):
    """T4-15: sinh toàn bộ hiệu ứng engine trong MỘT luồng nền (khoá: một lượt một lúc). Gọi khi đang sinh → trả Event của lượt đang
    chạy (không sinh song song đè cùng tệp). → threading.Event đặt khi xong. Lỗi ghi vào _hu['loi'] (trả trong /api/kho/hieu-ung)."""
    with _lap_khoa:
        if _hu["chay"] and _hu["xong"] is not None:
            return _hu["xong"]
        ev = threading.Event()
        _hu.update(chay=True, i=0, n=0, ten="", loi="", xong=ev, bat_dau=time.time())

    def td(i, n, ten):
        _hu.update(i=i, n=n, ten=ten)

    def chay():
        try:
            hieu_ung.sinh(ep=ep, tien_do=td)
        except Exception as ex:
            _hu["loi"] = f"Sinh hiệu ứng lỗi: {type(ex).__name__}: {ex}"[:300]
            chung.log(None, "(kho: " + _hu["loi"] + ")")
        finally:
            with _lap_khoa:
                _hu["chay"] = False
            ev.set()
    threading.Thread(target=chay, daemon=True, name="kho-sinh-hieu-ung").start()
    return ev


def _tinh_trang_hieu_ung():
    """{"dang_sinh": {i, n, ten, giay}, "chu"} khi đang sinh; {"loi": …} khi lượt sinh trước lỗi; {} khi không có gì"""
    ra = {}
    if _hu["chay"]:
        ra["dang_sinh"] = {"i": _hu["i"], "n": _hu["n"], "ten": _hu["ten"], "giay": round(time.time() - _hu["bat_dau"], 1)}
        ra["chu"] = f"Đang dựng hiệu ứng mẫu {_hu['i']}/{_hu['n'] or '?'} — mở lại tab sau ít phút để thấy đủ."
    if _hu.get("loi"):
        ra["loi"] = _hu["loi"]
    return ra


# ----------------------------------------------------------------------------- lập (SSE)
KET_GIAY = 300            # T4-07: lập không báo tiến độ quá ngần này giây → coi là kẹt (thống kê báo, bấm Lập lại sẽ huỷ bản kẹt)
HUY_CHO_GIAY = 30         # T4-07: huỷ → chờ luồng lập thoát tối đa ngần này giây, quá thì bỏ rơi (nó không ghi gì thêm sau cờ huỷ)


def _sse(ev, data):
    return f"event: {ev}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode("utf-8")


def _phat_lap(ev, d):
    for q in list(_lap_dang["nghe"]):
        try:
            q.put_nowait((ev, d))
        except Exception:
            pass


def _ha_co_lap(th=None):
    """hạ cờ lập (chỉ khi luồng giữ cờ là `th`, hoặc th=None). Gọi khi đã giữ _lap_khoa."""
    if th is None or _lap_dang.get("luong") is th:
        _lap_dang.update(chay=False, luong=None, huy=None)


def _don_lap_chet():
    """T4-07: luồng lập đã chết (bị giết, lỗi ngoài try) mà cờ còn True → tự hạ cờ. Gọi khi đã giữ _lap_khoa."""
    th = _lap_dang.get("luong")
    if _lap_dang["chay"] and th is not None and not th.is_alive():
        _ha_co_lap(th)


def _tinh_trang_lap():
    """→ dict cho thống kê: dang_lap, lap{bat_dau, dung_im_giay, dang_o, i, n, ket, loi}"""
    with _lap_khoa:
        _don_lap_chet()
        chay = _lap_dang["chay"]
        bay = time.time()
        im = round(bay - (_lap_dang.get("luc_tien_do") or bay), 1) if chay else 0
        tt = {"bat_dau": _lap_dang.get("bat_dau") or 0, "dung_im_giay": im, "dang_o": _lap_dang.get("ten") or "",
              "i": _lap_dang.get("i") or 0, "n": _lap_dang.get("n") or 0, "ket": bool(chay and im > KET_GIAY)}
    if tt["ket"]:
        tt["loi"] = (f"Lập chỉ mục đang kẹt ở «{tt['dang_o'] or '…'}» đã {int(im // 60)} phút (ổ mạng / tệp chưa tải về?) — "
                     "bấm Lập lại để huỷ bản kẹt và lập lại (hoặc /api/kho/lap?huy=1).")
    # kẹt → báo KHÔNG còn đang lập để giao diện mở lại nút Lập (bấm sẽ huỷ bản kẹt rồi lập mới)
    return {"dang_lap": bool(chay and not tt["ket"]), "lap": tt}


def huy_lap(cho=HUY_CHO_GIAY):
    """T4-07: đặt cờ huỷ cho lần lập đang chạy; chờ luồng thoát ≤ `cho` giây. Luồng kẹt trong lệnh đọc ổ (không ngắt được) → bỏ rơi:
    hạ cờ để lập lại được, luồng đó tự thoát khi lệnh trả về và không ghi thêm gì (lap kiểm cờ huỷ). → dict JSON."""
    with _lap_khoa:
        _don_lap_chet()
        if not _lap_dang["chay"]:
            return {"ok": True, "dang_lap": False, "chu": "Không có lần lập chỉ mục nào đang chạy."}
        ev, th = _lap_dang.get("huy"), _lap_dang.get("luong")
    if ev is not None:
        ev.set()
    if th is not None:
        th.join(timeout=max(0.0, cho))
    if th is not None and th.is_alive():
        chu = (f"Lần lập chỉ mục bị kẹt (luồng không phản hồi sau {cho:.0f} s, thường do ổ mạng / tệp chưa tải về) — đã bỏ qua nó; "
               "phần đã đo trước đó vẫn giữ, bấm Lập để lập lại.")
        with _lap_khoa:                                   # phát + hạ cờ trong cùng khoá: lần lập mới bắt đầu ngay sau không nhận nhầm 'het'
            if _lap_dang.get("luong") is th:
                _phat_lap("loi", {"loi": chu, "huy": True})
                _phat_lap("het", {})
                _ha_co_lap(th)
        return {"ok": True, "bo_roi": True, "chu": chu}
    return {"ok": True, "chu": "Đã huỷ lập chỉ mục — phần đã đo được giữ."}


def _chay_lap(ep, huy):
    """luồng lập chỉ mục. T4-07 (vòng 2): chỉ phát sự kiện SSE / cập nhật nhịp tim / hạ cờ khi CÒN là luồng giữ cờ
    (_lap_dang['luong'] is luồng này). Luồng đã bị huy_lap bỏ rơi mà tỉnh lại muộn thì im lặng — không gửi 'Đã huỷ' / 'het'
    vào hàng nghe của lần lập MỚI (trước đây SSE của lần mới nhận 'het' rồi đóng trong khi lần mới vẫn chạy)."""
    from kho import lap as lap_mod
    last = [0.0]
    toi = threading.current_thread()

    def phat(ev, d):
        with _lap_khoa:
            if _lap_dang.get("luong") is toi:
                _phat_lap(ev, d)
                return True
        return False

    def td(i, n, ten):
        t = time.time()
        with _lap_khoa:
            if _lap_dang.get("luong") is not toi:               # luồng bị bỏ rơi: không làm "tươi" nhịp tim của lần lập khác
                return
            _lap_dang.update(luc_tien_do=t, ten=ten, i=i, n=n)   # T4-07: nhịp tim cho thống kê (dung_im_giay)
        if n and i < n and t - last[0] < 0.15:
            return
        last[0] = t
        phat("tien_do", {"i": i, "n": n, "ten": ten})
    try:
        # 1.2.23 (K-18): lập ép KHÔNG xoá bảng muc trước — lap đo lại mọi tệp, ghi đè theo lô (cùng id), cuối cùng mới xoá mục mất.
        tk = lap_mod.lap(tien_do=td, bo_qua_cache=ep, huy=huy)
        tim.nap_lai()
        if phat("xong", tk):
            for c in tk.get("canh_bao") or []:                   # T4-08/K-09: ổ chưa cắm, quét lỗi, tệp quá hạn — hiện cho người dùng
                phat("loi", {"loi": c, "canh_bao": True})
            lam_nong_am()
    except lap_mod.LapBiHuy:
        try:
            tim.nap_lai()
        except Exception as ex:
            phat("tien_do", {"i": 0, "n": 0, "ten": f"(chưa nạp lại được danh mục: {type(ex).__name__})"})
        phat("loi", {"loi": "Đã huỷ lập chỉ mục — phần đã đo được giữ, không xoá gì; bấm Lập để làm tiếp phần còn lại.", "huy": True})
    except Exception as ex:
        chu = f"Lập chỉ mục lỗi: {type(ex).__name__}: {ex} — phần đã đo trước lúc lỗi vẫn được giữ."
        if not phat("loi", {"loi": chu}):                        # luồng đã bị bỏ rơi: không còn ai nghe → ghi nhật ký, không nuốt im
            chung.log(None, f"(kho: lần lập chỉ mục đã bị bỏ rơi kết thúc với lỗi — {chu})")
    finally:
        with _lap_khoa:
            if _lap_dang.get("luong") is toi:
                _phat_lap("het", {})
                _ha_co_lap(toi)


def _sse_mot_lan(*su_kien):
    def gen():
        for ev, d in su_kien:
            yield _sse(ev, d)
    return 200, "text/event-stream; charset=utf-8", gen(), {"Cache-Control": "no-store", "X-Accel-Buffering": "no"}


def _lap_sse(q):
    if q.get("huy") in ("1", "true"):                         # T4-07: /api/kho/lap?huy=1
        return _json(huy_lap())
    ep = q.get("ep") in ("1", "true")
    if _tinh_trang_lap()["lap"]["ket"]:                       # bản đang chạy kẹt → huỷ / bỏ rơi rồi lập mới
        huy_lap(cho=5)
    with _lap_khoa:
        dang = _lap_dang["chay"]
    if ep and not dang:                                       # K-18: lập ép đo lại cả kho — không chạy khi Studio đang dựng video
        try:
            from kho import gan_nghia as _gn
            s, mo_ta = _gn.studio_dang_dung()
        except Exception as ex:
            s, mo_ta = None, f"{type(ex).__name__}: {ex}"
        if s:
            return _sse_mot_lan(("bat_dau", {"moi": False}),
                                ("loi", {"loi": f"Studio đang dựng video ({mo_ta}) — lập ép (đo lại toàn bộ kho) để sau khi dựng xong; "
                                                "bấm Lập thường vẫn được."}), ("het", {}))
    hang = queue.Queue()
    with _lap_khoa:
        _don_lap_chet()
        _lap_dang["nghe"].append(hang)
        moi = not _lap_dang["chay"]
        if moi:
            huy = threading.Event()
            th = threading.Thread(target=_chay_lap, args=(ep, huy), daemon=True, name="kho-lap")
            _lap_dang.update(chay=True, luong=th, huy=huy, bat_dau=time.time(), luc_tien_do=time.time(), ten="", i=0, n=0)
            th.start()

    def gen():
        try:
            yield _sse("bat_dau", {"moi": moi})
            while True:
                try:
                    ev, d = hang.get(timeout=15)
                except queue.Empty:
                    yield b": giu-ket-noi\n\n"
                    continue
                yield _sse(ev, d)
                if ev == "het":
                    break
        finally:
            with _lap_khoa:
                if hang in _lap_dang["nghe"]:
                    _lap_dang["nghe"].remove(hang)
    return 200, "text/event-stream; charset=utf-8", gen(), {"Cache-Control": "no-store", "X-Accel-Buffering": "no"}


# ----------------------------------------------------------------------------- gắn nghĩa AI (1.2.19, SSE)
_gn = {"chay": False, "nghe": []}


def _gan_nghia_sse(q):
    from kho import gan_nghia as GN
    if q.get("uoc") in ("1", "true"):
        try:
            r = GN.chay(chi_uoc=True, in_ra=lambda s: None)
            so_muc = sum(sum(len(x) if isinstance(x, list) else 1 for x in t.get("muc", [])) if isinstance(t, dict) else 0 for t in [])
            theo = r.get("theo") or {}
            return _json({"viec": r.get("viec", 0), "uoc_usd": r.get("uoc_usd", 0), "so_muc": sum(int(t.get("muc", 0)) for t in theo.values()), "theo": theo})
        except Exception as ex:
            return _loi(f"không ước được: {ex}", 500)
    hang = queue.Queue()
    with _lap_khoa:
        _gn["nghe"].append(hang)
        moi = not _gn["chay"]
        if moi:
            _gn["chay"] = True

    def phat(ev, d):
        for x in list(_gn["nghe"]):
            try:
                x.put_nowait((ev, d))
            except Exception:
                pass

    def chay():
        try:
            try:
                ns = float(q.get("ngan_sach") or 3.0)
            except ValueError:
                ns = 3.0
            r = GN.chay(ngan_sach=ns, in_ra=lambda s: phat("dong", {"chu": s}))
            try:
                tim.nap_lai()
            except Exception as ex:
                phat("dong", {"chu": f"(chưa nạp lại được danh mục kho: {type(ex).__name__}: {ex})"})
            if r.get("dung"):                       # 1.2.23 (K-10): dừng sớm (hết lượt / chưa đăng nhập / mạng / Studio đang dựng) → báo rõ, không 'Xong'
                phat("loi", {"loi": r["dung"], "gan": r.get("gan", 0), "usd": r.get("usd", 0), "loai": r.get("loai_dung")})
            else:
                phat("xong", {"gan": r.get("gan", 0), "usd": r.get("usd", 0)})
        except Exception as ex:
            phat("loi", {"loi": f"{type(ex).__name__}: {ex}"})
        finally:
            with _lap_khoa:
                _gn["chay"] = False
            phat("het", {})
    if moi:
        threading.Thread(target=chay, daemon=True, name="kho-gan-nghia").start()

    def gen():
        try:
            yield _sse("bat_dau", {"moi": moi})
            while True:
                try:
                    ev, d = hang.get(timeout=15)
                except queue.Empty:
                    yield b": giu-ket-noi\n\n"
                    continue
                yield _sse(ev, d)
                if ev == "het":
                    break
        finally:
            with _lap_khoa:
                if hang in _gn["nghe"]:
                    _gn["nghe"].remove(hang)
    return 200, "text/event-stream; charset=utf-8", gen(), {"Cache-Control": "no-store", "X-Accel-Buffering": "no"}


# ----------------------------------------------------------------------------- xử lý
def xu_ly_day_du(duong, query=None, headers=None):
    q = _q(query)
    d = duong.split("?", 1)[0].rstrip("/")
    try:
        if d == "/api/kho/ds":
            try:
                trang, n = int(q.get("trang") or 1), int(q.get("n") or 60)
            except ValueError:
                return _loi("trang/n phải là số")
            r = tim.ds(q.get("loai") or None, q.get("q") or "", trang, n, q.get("sap") or "ten", cong_dung=q.get("cd") or None,
                       chua_dung=q.get("chua_dung") in ("1", "true"))
            r["muc"] = [_gon(m) for m in r["muc"]]
            if not _nong["chay"] and r["tong"]:
                lam_nong_am()
            return _json(r)
        if d == "/api/kho/tim":
            try:
                n = max(1, min(3001, int(q.get("n") or 12)))      # 1.4.2 (L05-3): Studio phân trang 60/lần + xin thừa 1 để biết còn mục
                nl = int(q["nl"]) if q.get("nl") else None
            except ValueError:
                return _loi("n/nl phải là số")
            ds = tim.tim(q.get("loai") or None, q.get("q") or "", n=n, cong_dung=q.get("cd") or None,
                         hop_khung=q.get("khung") or None, nang_luong=nl)
            return _json({"tong": len(ds), "muc": [dict(_gon(m), diem=m.get("diem"), khop=m.get("khop")) for m in ds]})
        if d == "/api/kho/giong":
            try:
                int(q.get("n") or 8)
            except ValueError:
                return _loi("n phải là số")                       # 1.2.19: tiếng/nhạc GIỐNG mục này (vân tay mel) — "cho tôi tiếng như tiếng này nhưng khác"
            m = tim.lay(q.get("id") or "")
            if not m:
                return _loi("không có id", 404)
            from kho import tai as _tai
            ds = _tai.giong(m, tim.tat_ca(), n=max(1, min(30, int(q.get("n") or 10))))
            return _json({"tong": len(ds), "muc": [dict(_gon(x), giong=x.get("giong")) for x in ds]})
        if d == "/api/kho/cong-dung":
            return _json({"muc": tim.cong_dung_ds(q.get("loai") or None)})
        if d == "/api/kho/goi-video":
            da = os.path.abspath(q.get("du_an") or "")
            if not da or not os.path.isfile(os.path.join(da, "viec.json")):
                return _loi("du_an không phải thư mục dự án (thiếu viec.json)", 404)
            p = os.path.join(da, "doc", "kho-video.json")
            if q.get("lam") in ("1", "true") or not os.path.isfile(p):
                from kho import goi_video
                return _json(goi_video.goi(da))
            return _json(chung.doc_json(p, {}))
        if d == "/api/kho/lay":
            m = tim.lay(q.get("id") or "")
            return _json(_gon(m, du=True)) if m else _loi("không có id", 404)
        if d in ("/api/kho/file", "/api/kho/nghe", "/api/kho/thu"):
            m = tim.lay(q.get("id") or "")
            if not m:
                return _loi("không có id", 404)
            kieu = q.get("kieu") or ("nghe" if d.endswith("nghe") else "thu" if d.endswith("thu") else "goc")
            if kieu == "nghe" and m["loai"] in ("nhac", "sfx"):
                return _tra_file(xem_truoc.nghe(m), headers)
            if kieu == "thu" and m["loai"] in ("nen", "video"):
                return _tra_file(xem_truoc.thu(m), headers)
            return _tra_file(m["duong"], headers, tai_ten=os.path.basename(m["duong"]))
        if d == "/api/kho/xem-truoc":
            m = tim.lay(q.get("id") or "")
            if not m:
                return _loi("không có id", 404)
            try:
                p = _xem_truoc(m, ep=q.get("ep") in ("1", "true"))
            except Exception as ex:
                return _loi(f"không tạo được xem trước: {ex}", 500)
            if not p:
                return _loi("loại này không có ảnh xem trước", 404)
            return _tra_file(p, headers)
        if d == "/api/kho/lap":
            return _lap_sse(q)
        if d == "/api/kho/gan-nghia":
            return _gan_nghia_sse(q)
        if d == "/api/kho/thong-ke":
            tk = tim.thong_ke()
            try:
                from kho import lich_su as _lsc
                tk["cau_hinh_kho"] = _lsc.cau_hinh_kho()
            except Exception:
                pass
            tk.update(_tinh_trang_lap())                 # 1.2.23 (T4-07): dang_lap + lap{dung_im_giay, dang_o, ket, loi}
            tk["dang_lam_nong"] = _nong["chay"]; tk["xem_truoc_am_con"] = _nong.get("con", 0)
            tk["lam_nong"] = {k: _nong.get(k) for k in ("ly_do", "loi", "loi_cuoi")}       # 1.2.23 (T4-14): vì sao tạm dừng / lỗi
            tk["hieu_ung"] = len(hieu_ung.danh_sach())
            return _json(tk)
        if d == "/api/kho/hieu-ung":
            ds = hieu_ung.danh_sach()
            if q.get("sinh") in ("1", "true") or (not ds and q.get("sinh") != "0"):
                # 1.2.23 (T4-15): sinh ở NỀN, một lần một lúc (nhiều request / nhiều cửa sổ dùng chung một lượt sinh); request chờ có hạn
                ev = sinh_hieu_ung_nen(ep=q.get("ep") in ("1", "true"))
                ev.wait(CHO_HIEU_UNG_GIAY)
                ds = hieu_ung.danh_sach()
            r = {"tong": len(ds), "muc": ds}
            r.update(_tinh_trang_hieu_ung())
            return _json(r)
        if d == "/api/kho/hieu-ung/file":
            kieu = q.get("kieu") or "mp4"
            if kieu not in ("mp4", "json", "jpg", "png"):
                return _loi("kieu sai")
            return _tra_file(hieu_ung.duong_file(q.get("id") or "", kieu), headers)
        return _loi("không có đường " + d, 404)
    except Exception as ex:
        return _loi(f"lỗi: {type(ex).__name__}: {ex}", 500)


def xu_ly(duong, query=None, headers=None):
    """bản gọn 3 giá trị theo KIEN-TRUC §10 (không Range: luôn 200 cả file)"""
    status, mime, body, hdr = xu_ly_day_du(duong, query, None)
    return status, mime, body


AI_UI = ("mo_ta", "tu_khoa", "cong_dung", "cam_xuc", "phong_cach", "mau_chu_dao", "nang_luong", "hop_khung", "hop_vai", "de_doc")


def _gon(m, du=False):
    """mục gửi cho UI (bỏ tu_khoa máy dài khi liệt kê; nghĩa AI giữ gọn)"""
    r = {k: v for k, v in m.items() if k not in ("tu_khoa", "pb", "bia", "ai", "diem", "khop") or du}
    ai = m.get("ai") or {}
    if ai:
        r["ai"] = {k: (ai[k][:8] if k == "tu_khoa" and not du else ai[k]) for k in AI_UI if ai.get(k)}
    r["co_xt"] = m["loai"] in ("font", "lut", "nhac", "sfx", "nen", "video", "icon", "anh") or bool(m.get("xem_truoc"))
    try:                                                   # 1.2.19: số video trên máy đã dùng + chữ ký tiếng (UI lọc "chưa dùng", hiện chữ ký)
        from kho import lich_su as _ls, tai as _tai
        r["da_dung"] = _ls.dem_toan_may().get(m["id"], 0)
        if m["loai"] in ("nhac", "sfx"):
            r["chu_ky"] = _tai.mo_ta(m.get("so_do"))
    except Exception:
        pass
    return r


if __name__ == "__main__":
    st, mi, body, h = xu_ly_day_du("/api/kho/thong-ke", {})
    print(st, mi, body.decode("utf-8")[:300])
