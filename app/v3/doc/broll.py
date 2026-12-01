# -*- coding: utf-8 -*-
"""MẮT B-ROLL — máy nhìn mọi video phụ / thư mục tư liệu người dùng đưa vào để AI biết CÓ GÌ, Ở GIÂY NÀO, rồi tự quyết ghép.
Không chọn hộ, không gợi ý: chỉ đo (thời lượng, khổ, tiếng, cắt cảnh, độ động, mặt người) và vẽ bảng khung có mốc giây.

  quet(du_an, duong_ds, log) → doc/b-roll.json + doc/b-roll/<n>.jpg (bảng 16 khung đều, có giây)
  soi(du_an, nguon, tu, den, fps) → doc/b-roll/soi-<n>-<tu>-<den>.jpg (dải khung dày một đoạn)
  python v3/doc/broll.py <du_an> <video|thư mục>…
"""
import os, sys, re, json, glob, hashlib, subprocess, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung
import cv2

DUOI = (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".mts", ".m2ts", ".ts", ".3gp")
TOI_DA_TEP = 16            # mỗi lần quét
TOI_DA_GIAY_PHAN_TICH = 240  # cắt cảnh/độ động chỉ đo trong 4 phút đầu (bảng khung vẫn cả video)
O_RONG = 270


def _ffprobe(p):
    try:
        return chung.ffprobe(p) or {}
    except Exception:
        return {}


def _bam(p):
    try:
        st = os.stat(p)
        return hashlib.md5(f"{os.path.abspath(p)}|{st.st_size}|{int(st.st_mtime)}".encode("utf-8")).hexdigest()[:10]
    except OSError:
        return hashlib.md5(p.encode("utf-8")).hexdigest()[:10]


def liet_ke(duong_ds, toi_da=TOI_DA_TEP):
    """đường dẫn tệp / thư mục → [tệp video] (đệ quy 1 cấp cho thư mục, bỏ tệp ẩn), giữ thứ tự, không trùng"""
    ra, bo = [], 0
    for d in duong_ds or []:
        d = os.path.expanduser(str(d))
        if os.path.isfile(d):
            if d.lower().endswith(DUOI) and d not in ra:
                ra.append(d)
            continue
        if os.path.isdir(d):
            for goc, dirs, files in os.walk(d):
                dirs[:] = sorted(x for x in dirs if not x.startswith("."))
                for f in sorted(files):
                    if f.startswith(".") or not f.lower().endswith(DUOI):
                        continue
                    p = os.path.join(goc, f)
                    if p in ra:
                        continue
                    if len(ra) >= toi_da:
                        bo += 1
                    else:
                        ra.append(p)
                if goc.count(os.sep) - d.count(os.sep) >= 1:
                    dirs[:] = []
    return ra, bo


def _nhan_giay(ra, n, cot, hang, moc):
    """ghi mốc giây lên từng ô của bảng đã ghép (PIL — không phụ thuộc fontconfig của ffmpeg)"""
    try:
        from PIL import Image, ImageDraw, ImageFont
        im = Image.open(ra).convert("RGB"); W, H = im.size
        cw = (W - 3 * 2 - 3 * (cot - 1)) / cot; ch = (H - 3 * 2 - 3 * (hang - 1)) / hang
        try:
            f = ImageFont.truetype(os.path.join(chung.duong("font_mac_dinh"), sorted(x for x in os.listdir(chung.duong("font_mac_dinh")) if x.lower().endswith(".ttf"))[0]), 15)
        except Exception:
            f = ImageFont.load_default()
        d = ImageDraw.Draw(im)
        for i, t in enumerate(moc[:n]):
            x = 3 + (i % cot) * (cw + 3); y = 3 + (i // cot) * (ch + 3)
            txt = f"{int(t // 60)}:{t % 60:04.1f}" if t >= 60 else f"{t:.1f}s"
            d.rectangle([x + 2, y + 2, x + 2 + 7.5 * len(txt) + 8, y + 22], fill=(0, 0, 0))
            d.text((x + 6, y + 4), txt, fill=(255, 255, 255), font=f)
        im.save(ra, quality=88)
    except Exception:
        pass


class LoiGiaiMa(RuntimeError):
    """1.2.23 (T3-04): giải mã một B-roll hỏng — treo (đứng im quá hạn), ffmpeg mã ≠ 0, hoặc đọc thiếu khung (tệp cụt / ffmpeg chết giữa chừng)"""


def _im_toi_da():
    """giây 'không có khung mới' coi là treo — cùng nguồn với chung.chay_ffmpeg: env STUDIO_FFMPEG_IM_TOI_DA → cau-hinh ffmpeg_im_toi_da_giay → 300 (≥ 30)"""
    try:
        v = float(os.environ.get("STUDIO_FFMPEG_IM_TOI_DA") or chung.cau_hinh().get("ffmpeg_im_toi_da_giay") or 300)
    except (TypeError, ValueError):
        v = 300.0
    return max(30.0, v)


def _khoa_hw(info):
    """khoá nhớ hwaccel_loi theo loại nguồn — CÙNG dạng với doc/proxy._khoa_hw (codec|4k|hd) để B-roll và proxy dùng chung trí nhớ"""
    return f"{info.get('codec') or '?'}|{'4k' if max(info.get('w') or 0, info.get('h') or 0) > 2200 else 'hd'}"


def _doc_khung(cmd, kich, xu_ly, im_toi_da=None):
    """1.2.23 (T3-04/F-10): chạy ffmpeg ghi rawvideo ra stdout, gọi xu_ly(buf) cho mỗi khung `kich` byte.
    Luồng riêng đọc ống; ffmpeg không nhả khung mới trong im_toi_da giây (thời gian Python xử lý khung KHÔNG tính) → giết, báo treo.
    Giữ đuôi stderr (không vứt vào DEVNULL), lấy mã thoát. → {"so_khung", "ma", "err", "treo": giây | None}"""
    import queue, threading
    im_toi_da = float(im_toi_da or _im_toi_da())
    try:
        pr_ = subprocess.Popen([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                               creationflags=0x08000000 if os.name == "nt" else 0)
    except OSError as ex:
        return {"so_khung": 0, "ma": 127, "err": f"{type(ex).__name__}: {ex}", "treo": None}
    hang = queue.Queue(maxsize=4)
    st = {"cho_tu": time.time(), "dung": False}
    err = []

    def _doc_err():
        try:
            for d in pr_.stderr:
                err.append(d)
                if len(err) > 200:
                    del err[:100]
        except Exception as ex:                       # ống đóng khi tắt ffmpeg — ghi lại chứ không bỏ im
            err.append(f"(đọc stderr dừng: {ex})".encode("utf-8"))

    def _doc_out():
        try:
            while not st["dung"]:
                st["cho_tu"] = time.time()
                buf = pr_.stdout.read(kich)
                st["cho_tu"] = None
                if len(buf) < kich:
                    break
                hang.put(buf)
        except Exception as ex:
            err.append(f"(đọc khung dừng: {ex})".encode("utf-8"))
        finally:
            st["cho_tu"] = None
            hang.put(None)
    t_err = threading.Thread(target=_doc_err, daemon=True); t_err.start()
    t_out = threading.Thread(target=_doc_out, daemon=True); t_out.start()
    n, treo = 0, None
    while True:
        try:
            buf = hang.get(timeout=0.5)
        except queue.Empty:
            c = st["cho_tu"]
            if c is not None and time.time() - c > im_toi_da:
                treo = int(time.time() - c)
                break
            continue
        if buf is None:
            break
        xu_ly(buf)
        n += 1
    st["dung"] = True
    if treo is not None:
        try:
            pr_.kill()
        except Exception:
            pass
    else:
        try:
            pr_.wait(timeout=60)                      # đã hết khung (EOF) — ffmpeg thoát ngay; không thoát trong 60 s thì giết
        except subprocess.TimeoutExpired:
            treo = 60
            pr_.kill()
    try:
        pr_.wait(timeout=10)
    except subprocess.TimeoutExpired:
        pass
    while True:                                       # nhả hàng để luồng đọc (đang put) thoát
        try:
            hang.get_nowait()
        except queue.Empty:
            break
    t_out.join(timeout=5); t_err.join(timeout=5)
    for f in (pr_.stdout, pr_.stderr):
        try:
            f.close()
        except Exception:
            pass
    return {"so_khung": n, "ma": pr_.returncode, "err": b"".join(e if isinstance(e, bytes) else str(e).encode() for e in err).decode("utf-8", "replace")[-800:],
            "treo": treo}


def _phan_tich(p, info, ra_anh, n=16, cot=8, hwaccel=None, khung_chinh=True, log=None):
    """giải mã (ffmpeg, hwaccel nếu có) ở 2 khung/giây khổ 320 → bảng khung có giây, cắt cảnh, độ động, mặt người. → (cat, dong, mat)
    1.2.23 (T3-04/F-10): đọc khung qua _doc_khung (canh treo, giữ stderr, mã thoát, đếm khung).
    - Lượt đầu chỉ giải mã KHUNG CHÍNH (-skip_frame nokey): ở lượt này chỉ treo / mã ≠ 0 là hỏng; ít / không có khung (GOP dài: clip AI,
      quay màn hình, video stock chỉ 1 khung chính) KHÔNG phải lỗi → giải mã đủ khung. Chỉ lượt giải mã đủ mới so số khung với dur×fps.
    - Lượt có card hỏng → chạy lại CPU CÙNG tham số; CHỈ khi CPU đọc được mà card không thì mới nhớ hwaccel_loi (phan-cung.json, chung
      với proxy) — tệp hỏng (CPU cũng hỏng) không làm card bị ép CPU oan. hwaccel_loi còn hiệu lực → CPU thẳng.
    - CPU vẫn hỏng → ném LoiGiaiMa (câu tiếng Việt kèm tên tệp), không ra kết quả cụt, không vẽ bảng."""
    import numpy as np
    log = log or (lambda m: None)
    dur = max(0.2, float(info.get("dur") or 0))
    fps_q = 2.0
    t_max = min(dur, TOI_DA_GIAY_PHAN_TICH)
    w0, h0 = float(info.get("w") or 9), float(info.get("h") or 16)
    w_ = 320; h_ = max(2, int(round(w_ * h0 / w0 / 2)) * 2)
    k_hw = _khoa_hw(info)
    if hwaccel is not None:
        hw = hwaccel
    else:
        pc = chung.phan_cung() or {}
        hw = pc.get("hwaccel") or "none"
        if hw != "none" and chung.loi_con_hieu_luc(pc, "hwaccel_loi", k_hw):     # loại nguồn này từng lỗi hwaccel (proxy/B-roll), còn hiệu lực → CPU
            log(f"b-roll: {k_hw} từng lỗi hwaccel {hw} (còn hiệu lực) → giải mã CPU")
            hw = "none"
    ff = chung.duong("ffmpeg")
    lm = chung.loc_mau_vao(info)                                   # 1.2.21: B-roll HDR/10-bit → bảng khung đúng màu (AI nhìn đúng)
    kich = w_ * h_ * 3
    n_t = n if dur >= 1.0 else 4
    moc_thumb = [dur * (i + 0.5) / n_t for i in range(n_t)]
    # số khung mong đợi ở lượt giải mã đủ: theo thời lượng HÌNH (nb_frames/fps khi container ghi) — tệp có tiếng dài hơn hình
    # không bị coi là cụt; tệp cụt thật (mdat bị cắt) vẫn mang nb_frames đầy đủ trong header nên vẫn bắt được
    dur_hinh = dur
    try:
        if int(info.get("nb_frames") or 0) > 0 and float(info.get("fps") or 0) > 0:
            dur_hinh = min(dur, int(info["nb_frames"]) / float(info["fps"]))
    except (TypeError, ValueError):
        pass
    so_mong = dur_hinh * fps_q if float(info.get("dur") or 0) > 0 else 0
    ten = os.path.basename(p)

    def _giai(hw_, kc):
        """MỘT lượt giải mã → trạng thái đo (khung, bảng, cắt cảnh, độ động, mặt) + kết quả đọc ống ("kq")"""
        # kc: chỉ giải mã KHUNG CHÍNH (-skip_frame nokey): 3K HEVC 88 s từ 145 s còn 18 s; đủ cho bảng khung 16 ô, cắt cảnh, mặt, độ động thô
        cmd = [ff, "-v", "error", "-nostdin"] + (["-skip_frame", "nokey"] if kc else []) + (["-hwaccel", hw_] if hw_ and hw_ != "none" else []) \
            + ["-i", p, "-an", "-t", f"{dur:.2f}", "-vf", f"fps={fps_q}," + (lm + "," if lm else "") + f"scale={w_}:{h_}",
               "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
        s = {"i": 0, "khac": 0, "hist": None, "nho": None, "det": None, "thumbs": {}, "cat": [], "dong_ds": [], "mat_co": [], "kc": kc, "hw": hw_}
        thumbs, cat, dong_ds, mat_co = s["thumbs"], s["cat"], s["dong_ds"], s["mat_co"]

        def xu_ly(buf):
            i = s["i"]
            fr = np.frombuffer(buf, np.uint8).reshape(h_, w_, 3)
            t = i / fps_q
            for j, mt in enumerate(moc_thumb):
                if j not in thumbs and t >= mt - 0.5 / fps_q:
                    thumbs[j] = (t, fr.copy())
            if t <= t_max:
                hsv = cv2.cvtColor(fr, cv2.COLOR_BGR2HSV)
                hist = cv2.calcHist([hsv], [0, 1], None, [16, 8], [0, 180, 0, 256]); cv2.normalize(hist, hist)
                nho = cv2.resize(fr, (64, max(2, int(64 * h_ / w_))), interpolation=cv2.INTER_AREA).astype(np.int16)
                if s["hist"] is not None:
                    tq = cv2.compareHist(s["hist"], hist, cv2.HISTCMP_CORREL)
                    d_ = float(np.abs(nho - s["nho"]).mean()) / 255.0
                    if d_ > 0.004:
                        s["khac"] += 1
                    dong_ds.append(d_)
                    if tq < 0.55 and d_ > 0.08 and (not cat or t - cat[-1] >= 0.4):
                        cat.append(round(t, 2))
                s["hist"], s["nho"] = hist, nho
                if i % int(fps_q) == 0:                           # mặt: 1 khung/giây
                    if s["det"] is None:
                        try:
                            from bia import bia as B
                            s["det"] = B._yunet(w_, h_)
                        except Exception as ex:
                            s["det"] = False
                            log(f"b-roll: không nạp được bộ dò mặt ({type(ex).__name__}: {ex}) — bỏ đo mặt người")
                    if s["det"]:
                        s["det"].setInputSize((w_, h_))
                        _, faces = s["det"].detect(np.ascontiguousarray(fr))
                        mat_co.append(1 if (faces is not None and len(faces)) else 0)
            s["i"] = i + 1
        s["kq"] = _doc_khung(cmd, kich, xu_ly)
        return s

    def _hong(r):
        """lỗi CHẮC CHẮN của một lượt → câu; None = đọc được. Lượt khung chính: thiếu / không có khung KHÔNG phải lỗi (GOP dài)."""
        kq = r["kq"]
        if kq["treo"] is not None:
            return f"giải mã đứng im {kq['treo']} s không ra khung (treo) — đã tắt"
        if kq["ma"] != 0:
            return f"ffmpeg lỗi mã {kq['ma']}: {kq['err'].strip()[-300:] or '(không có thông báo)'}"
        if r["kc"]:
            return None
        if r["i"] == 0:
            return "không giải mã được khung nào"
        if so_mong and r["i"] < so_mong * 0.97 - 2:
            return f"chỉ đọc được {r['i']}/{int(round(so_mong))} khung — tệp hỏng phần đuôi hoặc giải mã chết giữa chừng"
        return None

    def _thua(r):
        """lượt khung chính quá thưa (GOP dài / không có khung) → bảng, cắt cảnh không đủ → cần giải mã đủ khung"""
        return r["kc"] and (r["i"] == 0 or (t_max > 2 and r["khac"] / max(1.0, min(dur, t_max)) < 0.8))

    def _can_kiem(r):
        """T3-04 vòng 3: lượt khung chính KHÔNG treo, mã 0 mà vẫn đáng ngờ → câu lý do (cần giải mã đủ để so số khung); None = tin được.
        Tệp cụt GOP ngắn (máy quay/điện thoại 0,5–2 s): ffmpeg thoát mã 0, chỉ kêu 'Invalid data…' ở stderr, khung chính dày nên
        _thua = False → trước đây không bao giờ so số khung, tệp cụt được nhận + cache. Nay: (a) stderr có lỗi giải mã, hoặc
        (b) đọc thiếu so với số mong đợi quá 1 GOP cuối (khoảng giữa hai khung chính ước từ số khung KHÁC nhau đã thấy —
        khung lặp của bộ lọc fps giống hệt từng byte nên không tính) → giải mã đủ khung; lượt đó so số khung chặt."""
        if not r["kc"]:
            return None
        kq = r["kq"]
        if (kq.get("err") or "").strip():
            return f"stderr báo lỗi giải mã ({kq['err'].strip().splitlines()[-1][:120]})"
        if so_mong and r["i"]:
            giay_doc = r["i"] / fps_q
            gop = min(giay_doc, giay_doc / max(1, r["khac"] + 1))      # ước khoảng giữa hai khung chính (giây)
            cho_phep = 2 + gop * fps_q
            if r["i"] < so_mong * 0.97 - cho_phep:
                return f"lượt khung chính chỉ ra {r['i']}/{int(round(so_mong))} khung (thiếu quá 1 GOP cuối ≈ {gop:.1f} s)"
        return None

    r = _giai(hw, khung_chinh)
    while True:
        loi = _hong(r)
        if loi and r["hw"] != "none":                             # card hỏng ở lượt này → thử CPU CÙNG tham số trước khi kết luận
            log(f"b-roll {ten}: hwaccel {r['hw']} lỗi ({loi[:160]}) → giải mã lại bằng CPU")
            rc = _giai("none", r["kc"])
            loi_c = _hong(rc)
            if loi_c is None:                                     # CPU đọc được, card thì không → lỗi của card: nhớ (có thời hạn, chung với proxy)
                chung.nho_loi_phan_cung("hwaccel_loi", k_hw, loi)
                log(f"b-roll {ten}: CPU đọc được mà card {r['hw']} không → nhớ hwaccel_loi {k_hw} vào phan-cung.json")
            else:                                                 # CPU cũng hỏng → lỗi của TỆP, không đổ cho card
                log(f"b-roll {ten}: CPU cũng lỗi ({loi_c[:160]}) → tệp hỏng, không nhớ lỗi card")
            r, loi = rc, loi_c
        if loi:
            raise LoiGiaiMa(f"không đọc được B-roll `{ten}`: {loi}")
        if _thua(r):                                              # GOP dài: giải mã đủ khung (cùng card/CPU của lượt vừa đọc được)
            log(f"b-roll {ten}: khung chính thưa ({r['i']} khung) → giải mã đủ khung")
            r = _giai(r["hw"], False)
            continue
        ngo = _can_kiem(r)
        if ngo:                                                   # T3-04 vòng 3: nghi cụt → lượt giải mã đủ (so số khung chặt ở _hong)
            log(f"b-roll {ten}: {ngo} → giải mã đủ khung để kiểm tệp có cụt không")
            r = _giai(r["hw"], False)
            continue
        break
    dong_ds, mat_co, thumbs = r["dong_ds"], r["mat_co"], r["thumbs"]
    dong = round(min(1.0, (sum(dong_ds) / len(dong_ds)) / 0.12), 3) if dong_ds else None
    mat = round(sum(mat_co) / len(mat_co), 2) if mat_co else None
    try:
        from PIL import Image
        ds = [thumbs[j][1] for j in sorted(thumbs)]
        if ds:
            hang = max(1, (len(ds) + cot - 1) // cot)
            bang = Image.new("RGB", (cot * w_ + (cot + 1) * 3, hang * h_ + (hang + 1) * 3), (32, 32, 32))
            for k, fr in enumerate(ds):
                bang.paste(Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)), (3 + (k % cot) * (w_ + 3), 3 + (k // cot) * (h_ + 3)))
            bang.save(ra_anh, quality=86)
            _nhan_giay(ra_anh, len(ds), cot, hang, [thumbs[j][0] for j in sorted(thumbs)])
    except Exception as ex:
        log(f"b-roll {ten}: không vẽ được bảng khung ({type(ex).__name__}: {ex})")
    return r["cat"], dong, mat


def quet(du_an, duong_ds, log=None, ten_goc=None, han_giay=None):
    """→ dict {"muc": [...], "anh": [...]} và ghi doc/b-roll.json; mỗi mục: n, duong, ten, dur, w, h, fps, co_am, cat_canh, dong, mat, anh
    (tệp đọc lỗi: mục có "loi" thay cho số đo, không được nhớ — lần quét sau thử lại).
    1.2.23 (F-09): ghi b-roll.json SAU MỖI TỆP (dang_quet + cache các mục cũ chưa tới lượt) → lệnh bị ngắt giữa chừng thì lần sau chỉ quét
    phần còn lại. han_giay (tuỳ chọn): quá hạn thì không mở tệp mới, trả kq có "chua_quet" để chạy lại quét tiếp."""
    log = log or (lambda m: None)
    t_bd = time.time()
    tep, bo = liet_ke(duong_ds)
    thu = os.path.join(du_an, "doc", "b-roll")
    os.makedirs(thu, exist_ok=True)
    p_json = os.path.join(du_an, "doc", "b-roll.json")
    cu = chung.doc_json(p_json, {}) or {}
    cu_muc = {m.get("bam"): m for m in list(cu.get("cache") or []) + list(cu.get("muc") or []) if isinstance(m, dict) and m.get("bam")}
    goc = [str(d) for d in (duong_ds or [])]
    muc, chua = [], []

    def ghi(xong):
        da = {m.get("bam") for m in muc}
        kq_ = {"muc": muc, "bo": bo, "goc": goc, "ten_goc": ten_goc}
        if not xong:
            kq_.update(dang_quet=True, con_lai=len(tep) - len(muc))
        if not xong or chua:                                     # mục cũ chưa tới lượt — giữ để lần chạy lại dùng
            kq_["cache"] = [m for b_, m in cu_muc.items() if b_ not in da]
        if chua:
            kq_["chua_quet"] = chua
        chung.ghi_json(p_json, kq_)
        return kq_
    for i, p in enumerate(tep):
        b = _bam(p)
        if b in cu_muc and os.path.isfile(cu_muc[b].get("anh") or "") and not cu_muc[b].get("loi"):
            m = dict(cu_muc[b]); m["n"] = i
            muc.append(m)
            continue
        if han_giay is not None and time.time() - t_bd >= float(han_giay):
            chua = [os.path.abspath(x) for x in tep[i:]]
            log(f"b-roll: hết {float(han_giay):.0f} s của lệnh — còn {len(chua)} tệp chưa quét (đã nhớ {len(muc)} tệp); chạy lại để quét tiếp")
            break
        info = _ffprobe(p)
        ten = os.path.splitext(os.path.basename(p))[0]
        anh = os.path.join(thu, f"{i:02d}-{chung.slug(ten, 24)}-{b}.jpg")
        m = {"n": i, "bam": b, "duong": os.path.abspath(p), "ten": os.path.basename(p), "dur": round(float(info.get("dur") or 0), 2),
             "w": info.get("w"), "h": info.get("h"), "fps": round(float(info.get("fps") or 0), 2), "co_am": bool(info.get("co_am"))}
        if not info:                                            # T2-13: lý do thật (hết giờ / tệp chỉ trên mây / không phải video…)
            ly = (chung.ly_do_ffprobe(p) if hasattr(chung, "ly_do_ffprobe") else None) or "hỏng / không phải video / ổ bị rút"
            m.update(loi=f"ffprobe không đọc được tệp: {ly}", anh=None)
        else:
            try:
                if os.path.isfile(anh):
                    os.remove(anh)                              # ảnh cũ cùng tên (lần quét lỗi trước) không được coi là kết quả
                cat, dong, mat_ = _phan_tich(p, info, anh, log=log)
                ok = os.path.isfile(anh)
                m.update(cat_canh=cat, so_canh=len(cat) + 1, dong=dong, mat=mat_, anh=anh if ok else None)
            except Exception as ex:                             # LoiGiaiMa (treo/cụt/mã ≠ 0) hoặc lỗi đo — tệp này hỏng, tệp khác vẫn quét
                m.update(loi=str(ex)[:400] if isinstance(ex, LoiGiaiMa) else f"{type(ex).__name__}: {str(ex)[:300]}", anh=None)
        muc.append(m)
        if m.get("loi"):
            log(f"b-roll {i}: {m['ten']} LỖI — {m['loi']}")
        else:
            log(f"b-roll {i}: {m['ten']} {m['dur']}s {m['w']}x{m['h']} · {m['so_canh']} cảnh · động {m['dong']} · mặt {m['mat']}")
        ghi(xong=(i == len(tep) - 1))
    return ghi(xong=True)


def soi(du_an, nguon, tu, den, fps=None):
    """dải khung dày của một B-roll (nguon = chỉ số n trong b-roll.json hoặc đường dẫn) trong [tu, den] giây → ảnh"""
    kq = chung.doc_json(os.path.join(du_an, "doc", "b-roll.json"), {}) or {}
    p = None
    if isinstance(nguon, str) and os.path.isfile(nguon):
        p = nguon
    else:
        try:
            n = int(nguon)
            p = next((m["duong"] for m in kq.get("muc") or [] if m.get("n") == n), None)
        except Exception:
            p = None
    if not p:
        raise ValueError(f"không có B-roll `{nguon}` — chạy `nhanh broll <đường dẫn>` trước hoặc đưa đường dẫn tệp")
    ten = os.path.basename(p)
    try:
        tu, den = max(0.0, float(tu)), float(den)
    except (TypeError, ValueError):
        raise ValueError(f"soi B-roll `{ten}`: tu/den phải là số giây (nhận {tu!r}, {den!r})")
    if not den > tu:
        raise ValueError(f"soi B-roll `{ten}`: den ({den:g}s) phải lớn hơn tu ({tu:g}s)")
    info = _ffprobe(p)
    dur_tep = float(info.get("dur") or 0)
    ghi_chu = ""
    if dur_tep > 0:                                              # 1.2.23 (F-10 vòng 3): đoạn vượt thời lượng tệp → báo/kẹp rõ, không để
        if tu >= dur_tep:                                        # ffmpeg ra mã khó hiểu (rồi bị coi là card lỗi)
            raise ValueError(f"soi B-roll `{ten}`: đoạn [{tu:.1f}–{den:.1f}s] nằm ngoài thời lượng tệp ({dur_tep:.1f}s) — chọn tu < {dur_tep:.1f}")
        if den > dur_tep:
            ghi_chu = f"đoạn yêu cầu [{tu:.1f}–{den:.1f}s] vượt thời lượng tệp ({dur_tep:.1f}s) → soi [{tu:.1f}–{dur_tep:.1f}s]"
            den = dur_tep
            chung.log(du_an, f"b-roll soi: {ghi_chu}")
    dai = max(0.2, den - tu)
    fps = float(fps or min(8.0, max(2.0, 24.0 / dai)))
    n = max(1, int(dai * fps))
    cot = 6 if n > 12 else 4
    hang = max(1, (n + cot - 1) // cot)
    thu = os.path.join(du_an, "doc", "b-roll"); os.makedirs(thu, exist_ok=True)
    ra = os.path.join(thu, f"soi-{_bam(p)}-{tu:.1f}-{den:.1f}.jpg")
    try:
        os.remove(ra)                                            # ảnh cũ cùng tên không được trả lại như thể lần này thành công
    except FileNotFoundError:
        pass
    ff = chung.duong("ffmpeg")
    lm = chung.loc_mau_vao(info)
    vf = f"fps={fps}," + (lm + "," if lm else "") + f"scale={O_RONG}:-2,tile={cot}x{hang}:padding=3:margin=3:color=0x202020"
    pc = chung.phan_cung() or {}
    hw = pc.get("hwaccel") or "none"
    k_hw = _khoa_hw(info)
    if hw != "none" and chung.loi_con_hieu_luc(pc, "hwaccel_loi", k_hw):      # 1.2.23 (F-10): loại nguồn từng lỗi hwaccel (còn hiệu lực) → CPU thẳng
        hw = "none"

    def _lenh(hw_):
        return [ff, "-v", "error", "-y", "-nostdin"] + (["-hwaccel", hw_] if hw_ != "none" else []) + \
            ["-ss", f"{tu:.3f}", "-t", f"{dai:.3f}", "-i", p, "-vf", vf, "-frames:v", "1", "-q:v", "4", ra]
    ma, err = chung.chay_ffmpeg(_lenh(hw), du_an, f"soi b-roll {tu:.1f}–{den:.1f}s", dur=dai)      # 1.2.21: có tiến độ/treo
    if ma == 0 and not os.path.isfile(ra):
        ma, err = -1, "ffmpeg không ra ảnh (đoạn không có khung hình)"
    if ma != 0 and hw != "none":
        loi_card = err[-200:] if err else f"mã {ma}"
        ma, err = chung.chay_ffmpeg(_lenh("none"), du_an, f"soi b-roll {tu:.1f}–{den:.1f}s (CPU)", dur=dai)
        if ma == 0 and not os.path.isfile(ra):
            ma, err = -1, "ffmpeg không ra ảnh (đoạn không có khung hình)"
        if ma == 0:
            # 1.2.23 (F-10 vòng 3): CHỈ nhớ lỗi card khi CPU cùng tham số đọc được mà card thì không (như _phan_tich) — tệp/đoạn hỏng
            # (CPU cũng lỗi) không làm proxy + mọi B-roll cùng loại bị ép CPU oan trong thời hạn nhớ
            chung.nho_loi_phan_cung("hwaccel_loi", k_hw, loi_card)
        else:
            chung.log(du_an, f"b-roll soi `{ten}`: card và CPU cùng lỗi → lỗi của tệp/đoạn, không nhớ lỗi card")
    if ma != 0:                                                  # 1.2.23: không trả ảnh cũ/không có như thể thành công
        if ma == 124:
            ly = "giải mã treo"
        elif ma == -1:
            ly = str(err)
        else:
            ly = f"ffmpeg lỗi (mã {ma}; tệp hỏng / định dạng không đọc được / đoạn không có hình)"
        raise LoiGiaiMa(f"không vẽ được dải khung B-roll `{ten}` [{tu:.1f}–{den:.1f}s]: {ly}"
                        + (f" — {str(err).strip()[-300:]}" if ma != -1 and str(err).strip() else ""))
    _nhan_giay(ra, n, cot, hang, [tu + (i + 0.5) / fps for i in range(n)])
    kq = {"anh": ra, "so_khung": n, "fps": fps, "duong": p}
    if ghi_chu:
        kq["ghi_chu"] = ghi_chu
    return kq


def dong_tom_tat(du_an, toi_da=16):
    """các dòng cho bản tóm tắt AI (đọc được, có đường ảnh) — [] nếu chưa quét"""
    kq = chung.doc_json(os.path.join(du_an, "doc", "b-roll.json"), {}) or {}
    muc = kq.get("muc") or []
    if not muc and not kq.get("chua_quet"):
        return []
    L = [f"## B-ROLL / VIDEO PHỤ sẵn có ({len(muc)} tệp" + (f", còn {kq.get('bo')} tệp chưa quét" if kq.get("bo") else "") + ") — mỗi tệp một bảng 16 khung có mốc giây (MỞ ảnh để chọn đúng đoạn)"]
    if kq.get("dang_quet"):                                  # 1.2.23 (F-09): lần quét trước bị ngắt giữa chừng — phần đã quét vẫn dùng được
        L.append(f"- ⚠ lần quét trước DỪNG GIỮA CHỪNG (còn {kq.get('con_lai')} tệp) — chạy lại `nhanh broll <cùng đường dẫn>`: tệp đã quét được nhớ, chỉ quét phần còn lại")
    if kq.get("chua_quet"):
        L.append(f"- ⚠ còn {len(kq['chua_quet'])} tệp CHƯA QUÉT (hết thời gian lệnh) — chạy lại `nhanh broll <cùng đường dẫn>` để quét tiếp: "
                 + ", ".join(os.path.basename(x) for x in kq["chua_quet"][:6]) + (" …" if len(kq["chua_quet"]) > 6 else ""))
    for m in muc[:toi_da]:
        if m.get("loi"):                                     # 1.2.23 (T3-04): tệp đọc lỗi — báo rõ, không giả vờ "không có cắt cảnh/mặt"
            L.append(f"- b-roll {m['n']}: {m['ten']} · ĐỌC LỖI: {m['loi']}\n  đường: {m['duong']}")
            continue
        cc = m.get("cat_canh") or []
        L.append(f"- b-roll {m['n']}: {m['ten']} · {m['dur']}s {m.get('w')}×{m.get('h')} {m.get('fps')}fps · {'có tiếng' if m.get('co_am') else 'không tiếng'} · "
                 f"{m.get('so_canh', 1)} cảnh" + (f" (cắt tại {', '.join(f'{c:.1f}' for c in cc[:10])}{'…' if len(cc) > 10 else ''}s)" if cc else "")
                 + (f" · động {m['dong']}" if m.get('dong') is not None else "") + (f" · mặt người {int(m['mat'] * 100)}%" if m.get("mat") is not None else "")
                 + f"\n  đường: {m['duong']}" + (f"\n  ảnh: {m['anh']}" if m.get("anh") else ""))
    L.append("Dùng: lớp `video` {noi_dung:{duong:\"<đường>\", a:<giây trong b-roll>}, vi_tri:{w,h…}} — toàn khung w=h=1 (A-roll vẫn nghe tiếng), hoặc hộp nhỏ/nghiêng 3D (rot_x/rot_y); "
             "nhiều B-roll nối nhau = nhiều lớp video liền giờ; tiếng của B-roll: kieu_dang.am_db (số dB so với giọng, miền −40…+6; không ghi = không trộn tiếng B-roll; mức do AI/kênh chọn), mờ vào/ra tiếng: kieu_dang.am_mo (giây, 0…2; không ghi = chỉ chống tách tiếng). "
             "Nhìn kỹ một đoạn: `nhanh khung --nguon <n|đường> --tu <giây> --den <giây> [--fps]`.")
    return L


if __name__ == "__main__":
    kq = quet(sys.argv[1], sys.argv[2:], log=print)
    print("\n".join(dong_tom_tat(sys.argv[1])))
