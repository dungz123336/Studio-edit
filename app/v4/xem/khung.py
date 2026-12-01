# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.3.0 — XEM TRƯỚC MỘT KHUNG bằng CHÍNH engine dựng (cùng Lop.ve, cùng phụ đề, cùng font) → trình chỉnh sửa thấy đúng thứ sẽ xuất.

khung(du_an, t) → (png bytes, [hộp lớp]) — nền = khung nguồn (proxy) ở giây gốc tương ứng + camera; trên nền là mọi lớp đang hiện ở t
theo đúng thứ tự z và trạng thái hoạt ảnh. Lớp `sau_nguoi` vẽ như lớp thường (bản xem nhanh không tách người — ghi `xem_gan_dung`).
Bộ nhớ đệm theo (dự án, mtime ke-hoach.json): ctx + đối tượng lớp + cụm phụ đề lập một lần cho nhiều lần kéo thanh thời gian.
"""
import copy, io, os, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
for p in (os.path.join(APP, "v3"),):
    if p not in sys.path:
        sys.path.insert(0, p)

_KHOA = threading.RLock()
_DEM = {}            # du_an → {"khoa", "ctx", "lops", "pd", "cap"}


def _nap(du_an):
    import chung
    from dung import dung as _dung, lop as _lop
    kp = os.path.join(du_an, "ke-hoach.json")
    khoa = os.path.getmtime(kp) if os.path.isfile(kp) else None
    x = _DEM.get(du_an)
    if x and x["khoa"] == khoa:
        return x
    kh = chung.doc_json(kp) or {}
    if not kh.get("lop") and not kh.get("cat"):
        raise RuntimeError("dự án chưa có ke-hoach.json — dựng một lần (hoặc lưu thao tác) trước")
    kh = copy.deepcopy(kh)
    ctx = _dung.tao_ctx(du_an, kh)
    lops, loi = [], []
    for sp in sorted(kh.get("lop") or [], key=lambda s: (float(s.get("z", 0) or 0), float(s.get("t0", 0)))):
        try:
            lops.append((sp, _lop.tao_lop(sp, ctx)))
        except Exception as e:
            loi.append({"lop": sp.get("id"), "loi": f"{type(e).__name__}: {e}"[:200]})
    pd = []
    try:
        pds = kh.get("phu_de") or {}
        if pds and pds.get("che_do", "cum") != "tat":
            lj = chung.doc_json(os.path.join(du_an, "doc", "loi.json"))
            if lj:
                ctx.hop_lop = []; ctx.hop_lop_chu = []
                for sp, l in lops:
                    if sp.get("kieu") in ("chu", "khoi", "the", "hinh", "video", "py", "mau", "web"):
                        try:
                            lx, ly, lw, lh = l.khoi()
                            ctx.hop_lop.append((float(sp["t0"]), float(sp["t1"]), (lx, ly, lx + lw, ly + lh), sp.get("id")))
                            if sp.get("kieu") in ("chu", "khoi", "the"):
                                ctx.hop_lop_chu.append((float(sp["t0"]), float(sp["t1"])))
                        except Exception:
                            pass
                pd = _lop.phu_de_sang_lop(lj, ctx.cat, pds, ctx)
    except Exception as e:
        loi.append({"lop": "phu_de", "loi": f"{type(e).__name__}: {e}"[:200]})
    nguon = chung.doc_json(os.path.join(du_an, "doc", "nguon.json")) or {}
    proxy = [x.get("proxy") for x in (nguon.get("danh_sach") or []) if x.get("vai") == "chinh" and x.get("proxy")]
    if not proxy:
        p0 = _dung._proxy_chinh(du_an)
        proxy = [p0] if p0 else []
    # khoá ảnh lớp phủ theo TỪNG LỚP (spec + bối cảnh dựng chung: font, quyết định kênh, khung, mặt) — sửa một lớp chỉ vẽ lại lớp đó
    import hashlib, json as _json
    chung_k = hashlib.sha1(_json.dumps([kh.get("font"), kh.get("quyet_dinh"), kh.get("khung"), kh.get("phong_cach"), kh.get("cat"), kh.get("camera")],
                                       sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()[:12]
    hash_lop = {}
    for sp, l in lops + [(l.spec, l) for l in pd]:
        try:
            hash_lop[id(l)] = chung_k + hashlib.sha1(_json.dumps(sp, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()[:16]
        except Exception:
            hash_lop[id(l)] = f"{khoa}-{sp.get('id')}"
    x = {"khoa": khoa, "ctx": ctx, "lops": lops, "pd": pd, "proxy": proxy, "loi": loi, "cap": {}, "dur": float(kh.get("dur") or ctx.tong_dai()),
         "hash_lop": hash_lop}
    _DEM[du_an] = x
    return x


def _nen(x, t, W, H):
    import cv2, numpy as np
    ctx = x["ctx"]
    src, g = ctx.goc(t)
    p = x["proxy"][src] if src < len(x["proxy"]) else (x["proxy"][0] if x["proxy"] else None)
    if not p or not os.path.isfile(p):
        return np.full((H, W, 3), 40, np.uint8)
    cap = x["cap"].get(p)
    if cap is None:
        cap = x["cap"][p] = cv2.VideoCapture(p)
    cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, g) * 1000.0)
    ok, fr = cap.read()
    if not ok:
        return np.full((H, W, 3), 40, np.uint8)
    h0, w0 = fr.shape[:2]
    s = max(W / w0, H / h0)
    fr = cv2.resize(fr, (int(round(w0 * s)), int(round(h0 * s))), interpolation=cv2.INTER_LINEAR)
    y0, x0 = (fr.shape[0] - H) // 2, (fr.shape[1] - W) // 2
    fr = fr[y0:y0 + H, x0:x0 + W]
    try:
        z, cx, cy = ctx.camera_tai(t)
    except Exception:
        z, cx, cy = 1.0, 0.5, 0.5
    if z > 1.001:
        cw, ch = W / z, H / z
        a, b = int(round(cx * W - cw / 2)), int(round(cy * H - ch / 2))
        a, b = max(0, min(W - int(cw), a)), max(0, min(H - int(ch), b))
        fr = cv2.resize(fr[b:b + int(ch), a:a + int(cw)], (W, H), interpolation=cv2.INTER_LINEAR)
    return fr


def _dan(nen, rgba, x0, y0):
    import numpy as np
    H, W = nen.shape[:2]
    h, w = rgba.shape[:2]
    ax0, ay0, ax1, ay1 = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if ax1 <= ax0 or ay1 <= ay0:
        return
    s = rgba[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0].astype(np.float32)
    a = s[:, :, 3:4] / 255.0
    vung = nen[ay0:ay1, ax0:ax1].astype(np.float32)
    nen[ay0:ay1, ax0:ax1] = (s[:, :, 2::-1] * a + vung * (1 - a)).astype(np.uint8)       # RGBA → BGR


def khung(du_an, t, rong=540):
    """→ (jpg bytes, {"hop": [...], "loi": [...], "dur", "t"})"""
    import cv2
    du_an = os.path.abspath(du_an)
    with _KHOA:
        t0 = time.time()
        x = _nap(du_an)
        ctx = x["ctx"]
        W, H = int(ctx.W), int(ctx.H)
        t = max(0.0, min(float(t), max(0.0, x["dur"] - 1.0 / max(ctx.fps, 1))))
        nen = _nen(x, t, W, H)
        hop, loi = [], list(x["loi"])
        for sp, l in x["lops"] + [(l.spec, l) for l in x["pd"]]:
            a, b = float(sp.get("t0", 0)), float(sp.get("t1", 0))
            if not (a <= t < b):
                continue
            try:
                img = l.ve(t - a)
                hx0, hy0, hx1, hy1 = l.hop()
                _dan(nen, img, int(hx0), int(hy0))
                kx, ky, kw, kh = l.khoi()
                hop.append({"id": sp.get("id"), "kieu": sp.get("kieu"), "phu_de": sp in [p.spec for p in x["pd"]],
                            "khoi": [kx / W, ky / H, (kx + kw) / W, (ky + kh) / H], "sau_nguoi": bool(sp.get("sau_nguoi"))})
            except Exception as e:
                loi.append({"lop": sp.get("id"), "loi": f"{type(e).__name__}: {e}"[:200]})
        s = rong / W
        out = cv2.resize(nen, (int(W * s), int(H * s)), interpolation=cv2.INTER_AREA)
        ok, jpg = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, 88])
        return jpg.tobytes(), {"hop": hop, "loi": loi, "dur": x["dur"], "t": t, "khung": [W, H], "ms": int((time.time() - t0) * 1000)}


_DEM_PHU = {}            # khoá trạng thái các lớp → webp đã vẽ (khung tĩnh giống nhau vẽ một lần)


def _sau_nguoi(sp):
    if sp.get("sau_nguoi"):
        return True
    if sp.get("kieu") == "mau":
        try:
            from dung import lop as _lop
            return bool(_lop.the_mau(sp).get("lam_nen"))
        except Exception:
            return False
    return False


def _alpha_nguoi(x, du_an, t, W, H):
    """mặt nạ người (0..1, W×H) ở giây thành phẩm t từ rãnh tách người lần dựng gần nhất (cache/alpha-tl-*.mp4) | None"""
    import glob
    import cv2, numpy as np
    tl = sorted(glob.glob(os.path.join(glob.escape(du_an), "cache", "alpha-tl-*.mp4")), key=os.path.getmtime)
    if not tl:
        return None
    cap = x["cap"].get(tl[-1])
    if cap is None:
        cap = x["cap"][tl[-1]] = cv2.VideoCapture(tl[-1])
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(t * fps)))
    ok, fr = cap.read()
    if not ok:
        return None
    return cv2.resize(fr[:, :, 0], (W, H)).astype(np.float32) / 255.0


def lop_phu(du_an, t, rong=540):
    """1.3.0 — CHỈ các lớp phủ (chữ, đồ hoạ, phụ đề…) ở giây t, nền trong suốt, do CHÍNH engine vẽ → trình chỉnh sửa chồng lên video
    proxy đang phát. Lớp sau người được cắt theo mặt nạ người của lần dựng gần nhất (nếu có). Khung giống nhau (lớp đứng yên)
    trả từ bộ đệm theo khoá trạng thái. → (webp bytes, {"hop", "khoa", "t", "ms"})"""
    import cv2, numpy as np
    du_an = os.path.abspath(du_an)
    with _KHOA:
        t0 = time.time()
        x = _nap(du_an)
        ctx = x["ctx"]
        W, H = int(ctx.W), int(ctx.H)
        t = max(0.0, min(float(t), max(0.0, x["dur"] - 1.0 / max(ctx.fps, 1))))
        dang = []
        for sp, l in x["lops"] + [(l.spec, l) for l in x["pd"]]:
            a, b = float(sp.get("t0", 0)), float(sp.get("t1", 0))
            if a <= t < b:
                dang.append((sp, l, a))
        try:
            khoa = repr([(sp.get("id"), l.khoa(t - a)) for sp, l, a in dang]) + f"|{rong}|{x['khoa']}"
        except Exception:
            khoa = None
        hop = []
        pd_spec = [p.spec for p in x["pd"]]
        for sp, l, a in dang:
            try:
                kx, ky, kw, kh = l.khoi()
                hop.append({"id": sp.get("id"), "kieu": sp.get("kieu"), "phu_de": sp in pd_spec,
                            "khoi": [kx / W, ky / H, (kx + kw) / W, (ky + kh) / H], "sau_nguoi": _sau_nguoi(sp)})
            except Exception:
                pass
        co_sau = any(_sau_nguoi(sp) for sp, _, _ in dang)
        if khoa and not co_sau and khoa in _DEM_PHU:
            return _DEM_PHU[khoa], {"hop": hop, "khoa": khoa, "t": t, "ms": int((time.time() - t0) * 1000), "dem": True}
        nen = np.zeros((H, W, 4), np.float32)
        an = _alpha_nguoi(x, du_an, t, W, H) if co_sau else None
        for sp, l, a in dang:
            try:
                img = l.ve(t - a).astype(np.float32) / 255.0
                hx0, hy0, hx1, hy1 = [int(v) for v in l.hop()]
            except Exception:
                continue
            h, w = img.shape[:2]
            ax0, ay0, ax1, ay1 = max(0, hx0), max(0, hy0), min(W, hx0 + w), min(H, hy0 + h)
            if ax1 <= ax0 or ay1 <= ay0:
                continue
            s = img[ay0 - hy0:ay1 - hy0, ax0 - hx0:ax1 - hx0]
            sa = s[:, :, 3:4]
            if an is not None and _sau_nguoi(sp):
                sa = sa * (1.0 - an[ay0:ay1, ax0:ax1, None])
            v = nen[ay0:ay1, ax0:ax1]
            ra_a = sa + v[:, :, 3:4] * (1 - sa)
            v[:, :, :3] = (s[:, :, :3] * sa + v[:, :, :3] * v[:, :, 3:4] * (1 - sa)) / np.maximum(ra_a, 1e-6)
            v[:, :, 3:4] = ra_a
        sc = rong / W
        o = cv2.resize((nen * 255).clip(0, 255).astype(np.uint8), (int(W * sc), int(H * sc)), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".webp", cv2.cvtColor(o, cv2.COLOR_RGBA2BGRA), [cv2.IMWRITE_WEBP_QUALITY, 90])
        b = buf.tobytes()
        if khoa and not co_sau:
            if len(_DEM_PHU) > 600:
                _DEM_PHU.clear()
            _DEM_PHU[khoa] = b
        return b, {"hop": hop, "khoa": khoa, "t": t, "ms": int((time.time() - t0) * 1000)}


def lop_phu_khoang(du_an, tu, den, fps=10, rong=540):
    """1.3.0 — lớp phủ cho trình chỉnh sửa PHÁT MƯỢT: trong [tu, den], mỗi khung (theo fps) là danh sách lớp đang hiện
    [khoa, x, y, w, h] (toạ độ 0..1 của khung); ảnh từng lớp gửi MỘT lần theo khoá trạng thái (lớp đứng yên = 1 ảnh cho cả đoạn hiện,
    chỉ lúc chuyển động mới có ảnh mới). Lớp sau người cắt theo mặt nạ người của lần dựng gần nhất → khoá theo từng khung.
    Ảnh do CHÍNH engine vẽ (Lop.ve) → giống bản xuất. → {"khung": [[t, [[khoa, x, y, w, h], …]], …], "anh": {khoa: webp base64}, "ms"}"""
    import base64
    import cv2, numpy as np
    du_an = os.path.abspath(du_an)
    with _KHOA:
        t_bd = time.time()
        x = _nap(du_an)
        ctx = x["ctx"]
        W, H = int(ctx.W), int(ctx.H)
        sc = rong / W
        dur = x["dur"]
        ds = x["lops"] + [(l.spec, l) for l in x["pd"]]
        pd_spec = [l.spec for l in x["pd"]]
        sau = {id(l): _sau_nguoi(sp) for sp, l in ds}
        khung_ds, anh = [], {}
        thu_dia = os.path.join(du_an, "cache", "xem-phu")
        os.makedirs(thu_dia, exist_ok=True)
        n = max(1, int(round((float(den) - float(tu)) * fps)) + 1) if den > tu else 1
        for i in range(n):
            t = min(float(tu) + i / fps, max(0.0, dur - 1.0 / max(ctx.fps, 1)))
            muc = []
            an = None
            for sp, l in ds:
                a, b = float(sp.get("t0", 0)), float(sp.get("t1", 0))
                if not (a <= t < b):
                    continue
                try:
                    import hashlib
                    k = hashlib.sha1((f"{x['hash_lop'].get(id(l))}|{rong}|{repr(l.khoa(t - a))}" + (f"|{round(t * fps)}" if sau[id(l)] else "")).encode()).hexdigest()[:24]
                    hx0, hy0, hx1, hy1 = [int(v) for v in l.hop()]
                except Exception:
                    continue
                tep = os.path.join(thu_dia, k + ".webp")
                if k not in anh and k not in _DEM_PHU and os.path.isfile(tep):          # bộ đệm trên ĐĨA (mở lại dự án là có ngay)
                    try:
                        _DEM_PHU[k] = base64.b64encode(open(tep, "rb").read()).decode()
                    except OSError:
                        pass
                if k not in anh and k not in _DEM_PHU:
                    try:
                        img = l.ve(t - a)
                    except Exception:
                        continue
                    if sau[id(l)]:
                        if an is None:
                            an = _alpha_nguoi(x, du_an, t, W, H)
                        if an is not None:
                            h, w = img.shape[:2]
                            y0, x0 = max(0, hy0), max(0, hx0)
                            vung = an[y0:min(H, hy0 + h), x0:min(W, hx0 + w)]
                            img = img.copy()
                            img[y0 - hy0:y0 - hy0 + vung.shape[0], x0 - hx0:x0 - hx0 + vung.shape[1], 3] = (
                                img[y0 - hy0:y0 - hy0 + vung.shape[0], x0 - hx0:x0 - hx0 + vung.shape[1], 3] * (1 - vung)).astype(np.uint8)
                    w2, h2 = max(1, int(round(img.shape[1] * sc))), max(1, int(round(img.shape[0] * sc)))
                    o = cv2.resize(img, (w2, h2), interpolation=cv2.INTER_AREA)
                    ok, buf = cv2.imencode(".webp", cv2.cvtColor(o, cv2.COLOR_RGBA2BGRA), [cv2.IMWRITE_WEBP_QUALITY, 90])
                    if len(_DEM_PHU) > 3000:
                        _DEM_PHU.clear()
                    _DEM_PHU[k] = base64.b64encode(buf.tobytes()).decode()
                    try:
                        with open(tep, "wb") as f_:
                            f_.write(buf.tobytes())
                    except OSError:
                        pass
                anh[k] = _DEM_PHU[k]
                try:
                    kx, ky, kw, kh = l.khoi()
                    khoi = [round(kx / W, 4), round(ky / H, 4), round((kx + kw) / W, 4), round((ky + kh) / H, 4)]
                except Exception:
                    khoi = [hx0 / W, hy0 / H, hx1 / W, hy1 / H]
                muc.append([k, hx0 / W, hy0 / H, (hx1 - hx0) / W, (hy1 - hy0) / H, sp.get("id"), sp.get("kieu"), khoi,
                            1 if sp in pd_spec else 0])
            khung_ds.append([round(t, 3), muc])
        return {"khung": khung_ds, "anh": anh, "ms": int((time.time() - t_bd) * 1000), "fps": fps}


def do_che(du_an):
    """1.3.0 — SỐ ĐO (không ngưỡng): lớp nằm SAU NGƯỜI (sau_nguoi / mẫu lam_nen) bị người che bao nhiêu % nét vẽ, ở 3 mốc trong đoạn hiện.
    Dùng rãnh tách người theo dòng thời gian thành phẩm (cache/alpha-tl-*.mp4, máy tạo lúc dựng). AI / người dùng tự quyết sửa hay giữ.
    → [{"lop", "t", "che"}] (che = 0..100) — [] khi không có lớp sau người hoặc chưa có rãnh tách người."""
    import glob
    import cv2, numpy as np
    from dung import lop as _lop
    du_an = os.path.abspath(du_an)
    tl = sorted(glob.glob(os.path.join(glob.escape(du_an), "cache", "alpha-tl-*.mp4")), key=os.path.getmtime)
    if not tl:
        return []
    with _KHOA:
        x = _nap(du_an)
        ctx = x["ctx"]
        W, H = int(ctx.W), int(ctx.H)
        cap = cv2.VideoCapture(tl[-1])
        fps = cap.get(cv2.CAP_PROP_FPS) or ctx.fps
        ra = []
        try:
            for sp, l in x["lops"]:
                sau = bool(sp.get("sau_nguoi"))
                if not sau and sp.get("kieu") == "mau":
                    try:
                        sau = bool(_lop.the_mau(sp).get("lam_nen"))
                    except Exception:
                        sau = False
                if not sau:
                    continue
                a, b = float(sp["t0"]), float(sp["t1"])
                for t in (a + 0.15 * (b - a), (a + b) / 2, b - 0.15 * (b - a)):
                    try:
                        img = l.ve(t - a)
                        hx0, hy0, hx1, hy1 = [int(v) for v in l.hop()]
                    except Exception:
                        continue
                    cap.set(cv2.CAP_PROP_POS_FRAMES, int(round(t * fps)))
                    ok, fr = cap.read()
                    if not ok:
                        continue
                    pa = cv2.resize(fr[:, :, 0], (W, H)).astype(np.float32) / 255.0
                    la = img[:, :, 3].astype(np.float32) / 255.0
                    x0, y0, x1, y1 = max(0, hx0), max(0, hy0), min(W, hx1), min(H, hy1)
                    if x1 <= x0 or y1 <= y0:
                        continue
                    la_c = la[y0 - hy0:y1 - hy0, x0 - hx0:x1 - hx0]
                    tong = float(la_c.sum())
                    if tong < 50:
                        continue
                    ra.append({"lop": sp.get("id"), "t": round(t, 2), "che": round(100 * float((la_c * pa[y0:y1, x0:x1]).sum()) / tong, 1)})
        finally:
            cap.release()
        return ra


def quen(du_an):
    with _KHOA:
        x = _DEM.pop(os.path.abspath(du_an), None)
        if x:
            for c in x["cap"].values():
                try:
                    c.release()
                except Exception:
                    pass
