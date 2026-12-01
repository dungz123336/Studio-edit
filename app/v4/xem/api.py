# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.3.0 — API của TRÌNH CHỈNH SỬA (server.py chuyển mọi /api/v4/* sang đây).

GET  /api/v4/du-an?duong=          du-an.json + lời theo từ (thời gian thành phẩm) + thành phẩm/bìa + số đo
GET  /api/v4/khung?duong=&t=&rong= khung xem trước do CHÍNH engine dựng vẽ (ảnh + hộp lớp để chọn/kéo)
GET  /api/v4/tep?duong=            tệp trong thư mục dự án (thành phẩm, bìa) — có Range
GET  /api/v4/ds?viec=              các dự án của một việc (nút «Trình chỉnh sửa» trong chat)
GET  /api/v4/dung?duong=           trạng thái lần dựng / giao đang chạy
POST /api/v4/thao-tac {duong, ops} người dùng sửa (boi="nguoi") → chuẩn hoá lại → trả dự án mới + lỗi khuôn (nếu có)
POST /api/v4/hoan-tac {duong}
POST /api/v4/dung {duong, giao, bia} máy dựng (+ giao) bản đầy đủ ở nền
Mọi đường dẫn phải nằm trong thư mục chứa dự án của Studio.
"""
import base64, json, os, re, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
for p in (os.path.join(APP, "v4", "du_an"), HERE, os.path.join(APP, "v3")):
    if p not in sys.path:
        sys.path.insert(0, p)
import du_an as DA          # noqa: E402
import cau_v3 as CAU        # noqa: E402
import bam_lang as BAM      # noqa: E402

_DUNG = {}                  # du_an → {dang, bat_dau, xong, ma, log}
_KHOA_CH = threading.Lock()


def _goc():
    try:
        sys.path.insert(0, os.path.join(APP, "studio"))
        import don_rac
        return os.path.abspath(don_rac.thu_muc_du_an())
    except Exception:
        return None


def _hop_le(d):
    """thư mục dự án hợp lệ: nằm trong gốc dự án của Studio và có phieu.json"""
    if not d:
        return None
    d = os.path.abspath(d)
    g = _goc()
    if not g or os.path.normcase(os.path.commonpath([g, d])) != os.path.normcase(g):
        return None
    return d if os.path.isfile(os.path.join(d, "phieu.json")) else None


def _dam_bao(d):
    if not os.path.isfile(os.path.join(d, "du-an.json")):
        DA.ghi(d, CAU.tu_thu_muc(d))
    da = DA.doc(d)
    ac = da.get("am_chung") or {}
    if any(ac.get(k) for k in DA.DS_AM):             # 1.3.0: nhạc / SFX AI để trong am_chung → đưa lên rãnh Âm thanh (một lần, máy ghi)
        try:
            da, _ = DA.thuc_hien(d, [{"op": "dat", "dat": {"am_chung": ac}}], boi="may", ghi_chu="đưa nhạc nền / SFX lên rãnh Âm thanh")
        except DA.LoiKhuon:
            pass
    return da


def _chuan_hoa(d):
    """du-an.json → cong-thuc.json → ke-hoach.json (máy điền, giải font/kho) — để khung xem trước thấy ngay chỗ vừa sửa.
    → danh sách lỗi khuôn / vật lý của chuẩn hoá ([] khi ổn)."""
    ct = CAU.sang_cong_thuc(DA.doc(d))
    with open(os.path.join(d, "cong-thuc.json"), "w", encoding="utf-8") as f:
        json.dump(ct, f, ensure_ascii=False, indent=1)
    try:
        from ai import cong_thuc
        os.environ["STUDIO_V4"] = "1"            # 1.3.0: mép cắt của du-an.json là chân lý — chuẩn hoá chỉ ĐO, không dời mép
        kh, loi = cong_thuc.chuan_hoa(d, ct)
        return [{k: l.get(k) for k in ("id", "lop", "duong", "mo_ta") if l.get(k) is not None} for l in (loi or [])][:40]
    except Exception as e:
        return [{"id": "chuan_hoa", "mo_ta": f"{type(e).__name__}: {e}"[:300]}]


def _tu_thanh_pham(d, da):
    """lời theo TỪ, giây THÀNH PHẨM (theo rãnh video chính) — cho bảng lời thoại: bấm từ → nhảy tới; chọn từ → cắt đoạn"""
    try:
        with open(os.path.join(d, "doc", "loi.json"), encoding="utf-8") as f:
            lj = json.load(f)
    except (OSError, ValueError):
        return []
    tu = lj.get("tu") or []
    rv = next((r for r in da.get("ranh") or [] if r.get("loai") == "video"), None)
    doan = sorted((rv or {}).get("doan") or [], key=lambda x: float(x.get("t", 0)))
    ra = []
    for w in tu:
        a, b, src = float(w.get("a", 0)), float(w.get("b", 0)), int(w.get("src", 0))
        for x in doan:
            if x.get("tat") or int(x.get("nguon", 0)) != src:
                continue
            v0, v1 = float(x["vao"]), float(x["vao"]) + float(x["dai"])
            if v0 - 0.02 <= a < v1:
                t = float(x["t"]) + (a - v0)
                ra.append({"w": w.get("w"), "t": round(t, 3), "dai": round(max(0.05, min(b, v1) - a), 3), "a": a, "src": src, "doan": x["id"]})
                break
        else:
            ra.append({"w": w.get("w"), "t": None, "a": a, "b": b, "src": src})      # từ đã bị cắt khỏi video
    return ra


def _nhom_sua(ops):
    """1.3.0 — SỐ ĐO CHẤT LƯỢNG: người dùng phải sửa tay thứ gì (font? màu? vị trí? cắt?) — chỉ nhãn nhóm, không nội dung"""
    nhom = {}
    for o in ops or []:
        loai = o.get("op")
        if loai in ("xoa_doan", "tach_doan", "them_doan"):
            k = {"xoa_doan": "xoa", "tach_doan": "tach", "them_doan": "them"}[loai]
        else:
            ks = " ".join((o.get("dat") or {}).keys())
            k = ("font" if "font" in ks else "mau" if "mau" in ks else "vi_tri" if "vi_tri" in ks else "chu" if "text" in ks
                 else "co" if ".co" in ks or ks.startswith("co") else "cat" if ("vao" in ks or "dai" in ks or " t" in " " + ks)
                 else "phu_de" if "phu_de" in ks else "khac")
        nhom[k] = nhom.get(k, 0) + 1
    return nhom


def _ghi_so_do(nhom):
    try:
        sys.path.insert(0, os.path.join(APP, "scripts"))
        import so_do
        for k, n in nhom.items():
            so_do.ghi({"su_kien": "sua_tay", "loai": k, "so_buoc": n, "luc": time.time()})
    except Exception:
        pass


def _ds_anh(d):
    dd = os.path.join(d, "dung")
    try:
        return sorted(f for f in os.listdir(dd) if f.startswith("bia-") and f.endswith(".png"))
    except OSError:
        return []


_KHOA_MAU = threading.Lock() if "threading" in globals() else None


_KC_DS = {}


def _ds_kieu_chu():
    """104 kiểu chữ (CapCut + chỉnh tay) dựng được → lớp `khoi` sẵn dùng (font kênh, căn giữa) — bộ nhớ trong tiến trình"""
    if _KC_DS.get("ds") is not None:
        return _KC_DS["ds"]
    sc = os.path.join(APP, "scripts")
    if sc not in sys.path:
        sys.path.insert(0, sc)
    import kieu_chu as K
    ds = []
    muc = [{"ten": m, "nhom": "kiểu chữ"} for m in K.ma_v3()]    # mọi mã lõi v3 dựng được (mã nào lỗi thì bỏ ở dưới)
    for m in muc:
        try:
            l = K.lop_v3(m["ten"])
        except Exception:
            continue
        dong = []
        for x in (l.get("noi_dung") or {}).get("dong") or []:
            x = {k: v for k, v in x.items() if k in ("text", "dx", "dy", "tre", "kieu_dang", "lech", "xoay")}
            kd = dict(x.get("kieu_dang") or {}); kd.setdefault("font", "tieu_de"); kd.setdefault("dam", 800)
            x["kieu_dang"] = kd
            dong.append(x)
        if not dong:
            continue
        ds.append({"ma": m["ten"], "ten": l.get("ten_kieu") or m["ten"], "nhom": m.get("nhom"), "goc": l.get("goc") or "",
                   "lop": {"kieu": "khoi", "noi_dung": {"dong": dong}, "kieu_dang": {"can": "giua", "cach_dong": 1.05, "rong_max": 0.92}}})
    _KC_DS["ds"] = ds
    return ds


def _kho_dem():
    """số mục từng loại của kho (máy chủ kho cục bộ) — thư viện hiện đủ 100 %"""
    import urllib.request
    try:
        sys.path.insert(0, os.path.join(APP, "studio"))
        import du_lieu as _D
        cong = int((_D.cai_dat() or {}).get("cong_kho") or 4789)
    except Exception:
        cong = 4789
    try:
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with op.open(f"http://127.0.0.1:{cong}/api/kho/thong-ke", timeout=4) as r:
            return json.loads(r.read().decode("utf-8")).get("theo_loai") or {}
    except Exception:
        return {}


def _kho_trang(loai, q, trang):
    """duyệt kho THEO TRANG (60 mục / trang) qua máy chủ kho cục bộ — thư viện cuộn xuống tải tiếp tới hết (không còn kẹt ở 60 mục)"""
    import urllib.request, urllib.parse
    try:
        sys.path.insert(0, os.path.join(APP, "studio"))
        import du_lieu as _D
        cong = int((_D.cai_dat() or {}).get("cong_kho") or 4789)
    except Exception:
        cong = 4789
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    url = f"http://127.0.0.1:{cong}/api/kho/ds?" + urllib.parse.urlencode({"loai": loai, "q": q or "", "trang": int(trang), "n": 60})
    with op.open(url, timeout=8) as r:
        j = json.loads(r.read().decode("utf-8"))
    ds = [{"id": m.get("id"), "ten": m.get("ten"), "duong": m.get("duong"), "loai": m.get("loai"),
           "nhom": (m.get("nhom") or [""])[-1] if isinstance(m.get("nhom"), list) else m.get("nhom"), "the": (m.get("ai") or {}).get("tu_khoa") or []}
          for m in j.get("muc") or []]
    # 1.4.2 (5.6): kho liệt kê mỗi bài nhạc 2–4 lần (mp3 + wav, chép ở 2 thư mục) → gộp theo TÊN (bỏ đuôi, không phân biệt hoa thường),
    # ưu tiên bản wav (chất lượng gốc); tên khác nhau vẫn giữ đủ
    gon, theo_ten = [], {}
    for m in ds:
        k = os.path.splitext(os.path.basename(str(m.get("duong") or m.get("ten") or "")))[0].strip().lower()
        if not k:
            gon.append(m); continue
        if k in theo_ten:
            cu = theo_ten[k]
            if str(m.get("duong") or "").lower().endswith(".wav") and not str(cu.get("duong") or "").lower().endswith(".wav"):
                gon[gon.index(cu)] = m; theo_ten[k] = m
            continue
        theo_ten[k] = m; gon.append(m)
    return {"tong": j.get("tong"), "ds": gon, "gop_trung": len(ds) - len(gon)}


def _ds_mau():
    """83 mẫu đồ hoạ của engine (chữ hiệu ứng, thẻ, đồ hoạ, cảnh, giao diện, chèn ảnh, khung, CHUYỂN CẢNH) → thư viện trình chỉnh sửa.
    tham số mặc định = tham số vẽ ảnh xem trước (vi_du + xem_truoc) — người dùng sửa ở bảng thuộc tính."""
    v3 = os.path.join(APP, "v3")
    if v3 not in sys.path:
        sys.path.insert(0, v3)
    from dung import mau as M
    from dung.mau import bang as B
    ra = []
    for x in M.danh_sach():
        the = (M.lay(x["id"]) or {}).get("the") or {}
        ra.append({"id": x["id"], "nhom": x.get("nhom"), "ten": x.get("ten"), "mo_ta": x.get("mo_ta"), "toan_khung": bool(x.get("toan_khung")),
                   "hop": x.get("hop") or {}, "tham_so": x.get("tham_so") or {}, "mac_dinh": B.tham_so_xem_truoc(the)})
    return ra


def _anh_mau(mid):
    """ảnh xem trước MỘT khung của mẫu (cắt từ dải 6 khung engine vẽ, bộ đệm theo phiên engine) → đường .jpg"""
    import threading as _th
    global _KHOA_MAU
    if _KHOA_MAU is None:
        _KHOA_MAU = _th.Lock()
    v3 = os.path.join(APP, "v3")
    if v3 not in sys.path:
        sys.path.insert(0, v3)
    from dung.mau import bang as B
    from PIL import Image
    with _KHOA_MAU:                                   # vẽ lần lượt (máy không bị dồn 12 ảnh cùng lúc)
        dai = B.dai(mid)
        ra = os.path.splitext(dai)[0] + "-mot2.jpg"
        if not os.path.isfile(ra) or os.path.getmtime(ra) < os.path.getmtime(dai):
            import numpy as np
            im = Image.open(dai).convert("RGB")
            w, hh = 1080 // 4, 1920 // 4
            n = max(1, im.width // w)
            # khung CÓ NỘI DUNG nhất (độ lệch màu lớn nhất) — chuyển cảnh ở giữa dải hay trống / một màu
            i = max(range(n), key=lambda k: float(np.asarray(im.crop((k * w, 28, (k + 1) * w, 28 + hh)).resize((54, 96))).std()))
            im.crop((i * w, 28, (i + 1) * w, 28 + hh)).resize((w // 2, hh // 2)).save(ra, quality=82)
    return ra


DUOI_TU_LIEU = (".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".mp3", ".wav", ".m4a", ".aac")


def _nhap_tep(d, ds):
    """ảnh / video / âm thanh của khách → <dự án>/tu-lieu/ (liên kết cứng nếu cùng ổ = tức thì, không thì chép) → danh sách tư liệu"""
    import shutil
    thu = os.path.join(d, "tu-lieu"); os.makedirs(thu, exist_ok=True)
    ra = []
    for f in ds or []:
        f = str(f or "")
        if not (os.path.isfile(f) and f.lower().endswith(DUOI_TU_LIEU)):
            continue
        ten = os.path.basename(f)
        dich = os.path.join(thu, ten)
        if os.path.abspath(f) != os.path.abspath(dich):
            goc, duoi = os.path.splitext(ten); k = 1
            while os.path.exists(dich) and not _cung_tep(dich, f):   # 1.4.2 (L02-8): cùng tên + cùng cỡ chưa chắc cùng nội dung
                dich = os.path.join(thu, f"{goc}-{k}{duoi}"); k += 1
            if not os.path.exists(dich):
                try:
                    os.link(f, dich)
                except OSError:
                    shutil.copy2(f, dich)
        ra.append(dich)
    return _ds_tu_lieu(d)


def _cung_tep(a, b):
    """cùng nội dung? — cùng tệp (hardlink) hoặc cùng cỡ + cùng 1 MB đầu + 1 MB cuối (đủ phân biệt ảnh/video khác nhau, không đọc hết tệp lớn)"""
    try:
        if os.path.samefile(a, b):
            return True
        n = os.path.getsize(a)
        if n != os.path.getsize(b):
            return False
        with open(a, "rb") as fa, open(b, "rb") as fb:
            if fa.read(1 << 20) != fb.read(1 << 20):
                return False
            if n > (2 << 20):
                fa.seek(-(1 << 20), 2); fb.seek(-(1 << 20), 2)
                return fa.read() == fb.read()
            return True
    except OSError:
        return False


def _lam_dep_thu(d, t, muot, sang_da, sau, moi=0.0, thon=0.0):
    """khung 1080×1920 từ video GỐC tại giây t (thành phẩm) → trước / sau làm đẹp (cùng bộ lọc với bản xuất) — bộ đệm theo tham số"""
    import hashlib
    v3 = os.path.join(APP, "v3")
    if v3 not in sys.path:
        sys.path.insert(0, v3)
    from dung import ghep as _G
    da = DA.doc(d)
    rv = next((r for r in da["ranh"] if r.get("loai") == "video"), None)
    x = next((x for x in sorted((rv or {}).get("doan") or [], key=lambda y: float(y["t"])) if not x.get("tat") and float(x["t"]) <= t < float(x["t"]) + float(x["dai"])), None)
    if not x:
        raise ValueError("đầu phát không nằm trên video chính")
    ng = (da.get("nguon") or [])
    src = ng[int(x.get("nguon", 0))].get("duong") if int(x.get("nguon", 0)) < len(ng) else None
    if not (src and os.path.isfile(src)):
        raise FileNotFoundError("không thấy video gốc")
    giay = float(x["vao"]) + (t - float(x["t"]))
    thu = os.path.join(d, "dung", "lam-dep"); os.makedirs(thu, exist_ok=True)
    key = hashlib.sha1(json.dumps([src, round(giay, 2), round(muot, 2), round(sang_da, 2), round(moi, 2), round(thon, 2), sau, 2]).encode()).hexdigest()[:14]
    ra = os.path.join(thu, key + ".jpg")
    if os.path.isfile(ra):
        return ra
    try:                                              # 1.4.2: xem thử bằng ĐÚNG bộ làm đẹp theo mặt sẽ dùng khi xuất (khi máy có bộ điểm mặt)
        from dung import lam_dep as _LD
        import chung as _ch
        if _LD.co_the():
            import cv2
            a_, b_ = _LD.khung_thu(src, giay, _LD.chuan({"muot": muot, "sang_da": sang_da, "moi": moi, "thon": thon}), cao=1920,
                                   loc_mau=_ch.loc_mau_vao(_ch.ffprobe(src) or {}) or "")
            if a_ is not None:
                anh = b_ if sau else a_
                h_, w_ = anh.shape[:2]
                tl = max(1080 / w_, 1920 / h_)
                anh = cv2.resize(anh, (int(w_ * tl + .5), int(h_ * tl + .5)))
                y0, x0 = (anh.shape[0] - 1920) // 2, (anh.shape[1] - 1080) // 2
                t_ = _tam(ra)
                cv2.imwrite(t_ + ".jpg", anh[y0:y0 + 1920, x0:x0 + 1080], [cv2.IMWRITE_JPEG_QUALITY, 88])
                os.replace(t_ + ".jpg", ra)
                return ra
    except Exception as e:
        print(f"xem thử làm đẹp theo mặt lỗi, dùng cách toàn khung: {type(e).__name__}: {e}", flush=True)
    loc = ["[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920[f]"]
    loc += _G.bo_loc_mau({"lam_dep": {"muot": muot, "sang_da": sang_da}}, None, "[f]", "[v]") if sau else ["[f]format=yuvj420p[v]"]
    t_ = _tam(ra)
    _ffmpeg_chay(["-ss", f"{giay:.3f}", "-i", src, "-frames:v", "1", "-filter_complex", ";".join(loc), "-map", "[v]", "-q:v", "3", t_], toi_da=120)
    os.replace(t_, ra)
    for f in sorted(os.listdir(thu), key=lambda f: os.path.getmtime(os.path.join(thu, f)))[:-40]:   # giữ 40 ảnh gần nhất
        try:
            os.remove(os.path.join(thu, f))
        except OSError:
            pass
    return ra


def _ds_tu_lieu(d):
    thu = os.path.join(d, "tu-lieu")
    try:
        ds = sorted(os.listdir(thu), key=lambda f: -os.path.getmtime(os.path.join(thu, f)))
    except OSError:
        return []
    ra = []
    for f in ds:
        if not f.lower().endswith(DUOI_TU_LIEU):
            continue
        loai = "video" if f.lower().endswith((".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi")) else "am" if f.lower().endswith((".mp3", ".wav", ".m4a", ".aac")) else "anh"
        ra.append({"ten": f, "loai": loai, "duong": os.path.join(thu, f), "tep": "tu-lieu/" + f})
    return ra


def _anh_video(d, ten):
    """ảnh đại diện của video tư liệu (khung ở 1 s) — bộ đệm cạnh tệp"""
    f = os.path.join(d, "tu-lieu", ten)
    ra = os.path.join(d, "tu-lieu", ".anh", ten + ".jpg")
    if not os.path.isfile(ra):
        os.makedirs(os.path.dirname(ra), exist_ok=True)
        t = _tam(ra)
        _ffmpeg_chay(["-ss", "1", "-i", f, "-frames:v", "1", "-vf", "scale=-2:240", t], toi_da=60)
        os.replace(t, ra)
    return ra


def get(h, p, q):
    if p == "/api/v4/kieu-chu-ds":                  # 104 kiểu chữ dựng được (lớp khối sẵn dùng)
        try:
            return h.json_({"ds": _ds_kieu_chu()})
        except Exception as e:
            return h.json_({"ds": [], "loi": f"{type(e).__name__}: {e}"[:300]})
    if p == "/api/v4/kho":                          # duyệt kho theo trang
        try:
            return h.json_(_kho_trang(q.get("loai") or "nhac", q.get("q") or "", q.get("trang") or 0))
        except Exception as e:
            return h.json_({"ds": [], "loi": f"kho chưa sẵn sàng: {type(e).__name__}"})
    if p == "/api/v4/kho-dem":
        return h.json_({"dem": _kho_dem()})
    if p == "/api/v4/mau-ds":                       # thư viện mẫu đồ hoạ / chuyển cảnh của engine
        try:
            return h.json_({"ds": _ds_mau()})
        except Exception as e:
            return h.json_({"ds": [], "loi": f"{type(e).__name__}: {e}"[:300]})
    if p == "/api/v4/mau-anh":                      # ảnh xem trước một mẫu
        mid = str(q.get("id") or "")
        if not mid.startswith("mau."):
            return h.loi(400, "id mẫu sai")
        try:
            return h.tep(_anh_mau(mid))
        except Exception as e:
            return h.loi(404, f"chưa vẽ được mẫu: {type(e).__name__}")
    if p == "/api/v4/ds":
        try:
            sys.path.insert(0, os.path.join(APP, "studio"))
            import dong_co
            ds = [x for x in dong_co._du_an_cua(q.get("viec") or "") if _hop_le(x)]
        except Exception as e:
            ds = []
        return h.json_({"du_an": ds})
    d = _hop_le(q.get("duong"))
    if not d:
        return h.loi(400, "đường dự án không hợp lệ")
    if p == "/api/v4/du-an":
        if q.get("chi_doc") == "1":                # 1.4.2 (L09-9): Diễn hoạ / trang chỉ xem — KHÔNG tạo du-an.json, không ghi cong-thuc / ke-hoach
            if not os.path.isfile(os.path.join(d, "du-an.json")):
                return h.json_({"du_an": None, "chua_mo": True})
            da = DA.doc(d)
        else:
            da = _dam_bao(d)
            if not os.path.isfile(os.path.join(d, "ke-hoach.json")):
                _chuan_hoa(d)
        k = {}
        try:
            k = json.load(open(os.path.join(d, "kiem.json"), encoding="utf-8"))
        except (OSError, ValueError):
            pass
        kh = {}
        try:
            kh = json.load(open(os.path.join(d, "ke-hoach.json"), encoding="utf-8"))
        except (OSError, ValueError):
            pass
        che = []
        if q.get("che") == "1":
            try:
                import khung as K
                che = [{"id": "che_sau_nguoi", "lop": c["lop"], "t": c["t"], "mo_ta": f"người che {c['che']}% nét chữ của lớp sau người"}
                       for c in K.do_che(d) if c["che"] >= 1]
            except Exception:
                che = []
        am_duong = {}                                # 1.3.0 (L13): tệp máy đã giải cho từng âm (nghe thử trong trình chỉnh sửa)
        for loai_am in ("nhac", "nhac_them", "sfx", "loi_doc"):
            v = (kh.get("am") or {}).get(loai_am)
            for x in ([v] if isinstance(v, dict) else v or []):
                if isinstance(x, dict) and x.get("id") and x.get("duong"):
                    am_duong[str(x["id"])] = x["duong"]
        return h.json_({"duong": d, "du_an": da, "tu": _tu_thanh_pham(d, da), "dur": kh.get("dur"), "khung": kh.get("khung_tk") or kh.get("khung"), "am_duong": am_duong,
                        "thanh_pham": os.path.isfile(os.path.join(d, "dung", "thanh-pham.mp4")), "bia": _ds_anh(d),
                        "do_luong": (k.get("do_luong") or []) + che, "canh_bao": [c for c in k.get("canh_bao") or [] if not c.get("thong_tin")][:40],
                        "nguoi_da_sua": DA.ai_sua_gi(d, "nguoi")[-200:], "dung": _trang_dung(d), "co_the": DA.co_the(d),
                        "luu_luc": os.path.getmtime(os.path.join(d, "du-an.json"))})
    if p == "/api/v4/khung":
        import khung as K
        try:
            jpg, m = K.khung(d, float(q.get("t") or 0), rong=int(q.get("rong") or 540))
        except Exception as e:
            return h.json_({"loi": f"{type(e).__name__}: {e}"[:400]})
        m["anh"] = "data:image/jpeg;base64," + base64.b64encode(jpg).decode()
        return h.json_(m)
    if p == "/api/v4/lam-dep-thu":                  # ảnh một khung GỐC (ban=truoc) hoặc đã làm đẹp (ban=sau) tại giây t của dòng thời gian
        try:
            return h.tep(_lam_dep_thu(d, float(q.get("t") or 0), float(q.get("muot") or 0), float(q.get("sang_da") or 0), q.get("ban") == "sau",
                                      float(q.get("moi") or 0), float(q.get("thon") or 0)))
        except Exception as e:
            return h.loi(404, f"chưa lấy được khung: {type(e).__name__}: {e}"[:200])
    if p == "/api/v4/tu-lieu":                      # ảnh / video / âm thanh khách đã thêm vào dự án
        return h.json_({"ds": _ds_tu_lieu(d)})
    if p == "/api/v4/anh-video":
        try:
            return h.tep(_anh_video(d, os.path.basename(q.get("ten") or "")))
        except Exception:
            return h.loi(404, "chưa có ảnh")
    if p == "/api/v4/tep":
        f = os.path.abspath(os.path.join(d, q.get("ten") or ""))
        if os.path.normcase(os.path.commonpath([d, f])) != os.path.normcase(d) or not os.path.isfile(f):
            return h.loi(404, "không có tệp")
        return h.tep(f)
    if p == "/api/v4/dung":
        return h.json_(_trang_dung(d))
    if p == "/api/v4/am-xem":
        try:
            f = _am_xem(d)
        except Exception as e:
            return h.loi(500, f"không ghép được tiếng xem trước: {type(e).__name__}: {e}"[:300])
        return h.tep(f) if f else h.loi(404, "dự án chưa có tiếng gốc")
    if p == "/api/v4/nen-xem":                     # proxy nền đã cắt + tiếng (đường dẫn tệp; tạo nếu chưa có)
        try:
            f = _nen_xem(d, lam_lai=q.get("lam_lai") == "1")
        except Exception as e:
            return h.json_({"loi": f"không tạo được proxy xem: {type(e).__name__}: {e}"[:300]})
        return h.json_({"ten": os.path.relpath(f, d).replace("\\", "/")} if f else {"loi": "dự án chưa có proxy nguồn"})
    if p == "/api/v4/ban-xem":                     # proxy nhẹ của bản đã dựng (phát mượt; bản gốc nét giữ nguyên để giao)
        try:
            f = _ban_xem(d)
        except Exception as e:
            return h.json_({"loi": f"không tạo được bản xem: {type(e).__name__}: {e}"[:300]})
        return h.json_({"ten": os.path.relpath(f, d).replace("\\", "/")} if f else {"loi": "chưa có thành phẩm"})
    if p == "/api/v4/dai-anh":                     # dải ảnh khung của video chính (theo dòng thời gian hiện tại) cho dòng thời gian
        try:
            f, n, buoc = _dai_anh(d)
        except Exception as e:
            return h.json_({"loi": f"{type(e).__name__}: {e}"[:300]})
        return h.json_({"ten": os.path.relpath(f, d).replace("\\", "/"), "so": n, "buoc": buoc} if f else {"loi": "chưa có proxy nền"})
    if p == "/api/v4/song-am":                     # sóng âm tiếng gốc (đỉnh mỗi 50 ms, 0..255) theo dòng thời gian hiện tại
        try:
            return h.json_(_song_am(d) or {"loi": "chưa có proxy nền"})
        except Exception as e:
            return h.json_({"loi": f"{type(e).__name__}: {e}"[:300]})
    if p == "/api/v4/lop-phu":                     # lớp phủ theo khoảng (ảnh từng lớp một lần theo khoá trạng thái)
        try:
            tu = float(q.get("tu") or 0)
            den = float(q.get("den") or tu)
            fps_ = max(1, min(30, int(float(q.get("fps") or 15))))          # 1.4.2 (L10-9): kẹp — fps=0 chia cho 0, fps lớn vẽ hàng nghìn khung
            rong_ = max(120, min(1080, int(float(q.get("rong") or 540))))
            return h.json_(_lop_phu(d, tu, min(den, tu + 10), fps_, rong_))
        except Exception as e:
            return h.json_({"loi": f"{type(e).__name__}: {e}"[:300]})
    return h.loi(404, "không có đường " + p)


def _lop_phu(d, tu, den, fps, rong):
    """1.4.2 (L01-18): vẽ lớp phủ trong tiến trình server; server chạy bằng Python THIẾU skia (bộ mở dự phòng / Python hệ thống) →
    vẽ bằng Python của Studio (.venv) ở tiến trình con thay vì đứng mãi «chuẩn bị lớp phủ 0 %»"""
    try:
        import skia  # noqa: F401
        import khung as K
        return K.lop_phu_khoang(d, tu, den, fps=fps, rong=rong)
    except ModuleNotFoundError as e:
        if "skia" not in str(e):
            raise
    sys.path.insert(0, os.path.join(APP, "studio"))
    import du_lieu as _D
    py = _D.py_skill()
    ma = ("import sys, json; sys.path[:0] = [%r, %r, %r]; import khung as K; "
          "sys.stdout.reconfigure(encoding='utf-8'); print(json.dumps(K.lop_phu_khoang(%r, %r, %r, fps=%d, rong=%d)))"
          % (HERE, os.path.join(APP, "v3"), os.path.join(APP, "v4", "du_an"), d, tu, den, fps, rong))
    r = subprocess.run([py, "-c", ma], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
                       creationflags=0x08000000 if os.name == "nt" else 0)
    if r.returncode != 0:
        raise RuntimeError("không vẽ được lớp phủ: " + (r.stderr or "")[-200:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def _ffmpeg_chay(lenh, toi_da=900, cwd=None):
    import chung
    r = subprocess.run([chung.duong("ffmpeg"), "-nostdin", "-v", "error", "-y", *lenh], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", stdin=subprocess.DEVNULL, timeout=toi_da, creationflags=0x08000000 if os.name == "nt" else 0, cwd=cwd)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or "")[-300:])


def _bo_cu(thu, dau, giu):
    for f in os.listdir(thu):
        if f.startswith(dau) and os.path.join(thu, f) != giu:
            try:
                os.remove(os.path.join(thu, f))
            except OSError:
                pass


def _tam(ra):
    """1.3.0: tệp tạm RIÊNG cho từng tiến trình / luồng, nằm ngoài tên tiền tố (_bo_cu không xoá nhầm). Trước: hai tiến trình (chuẩn bị nền
    sau khi giao + mở trình chỉnh sửa) cùng ghi một `.tam.mp4` → tệp xem trước hỏng, trình duyệt quay «Đang chuẩn bị» mãi."""
    import threading
    thu = os.path.join(os.path.dirname(ra), "tam"); os.makedirs(thu, exist_ok=True)
    goc, duoi = os.path.splitext(os.path.basename(ra))
    return os.path.join(thu, f"{goc}.{os.getpid()}-{threading.get_ident()}{duoi}")


def _lanh(f):
    """giải mã thử cả tệp (nhanh với 540p) — hỏng → False"""
    import chung
    try:
        r = subprocess.run([chung.duong("ffmpeg"), "-nostdin", "-v", "error", "-skip_frame", "nokey", "-i", f, "-map", "0:v", "-f", "null", "-"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=300, creationflags=0x08000000 if os.name == "nt" else 0)
        return r.returncode == 0 and not (r.stderr or "").strip()
    except (OSError, subprocess.SubprocessError):
        return False


def _dung_lai_proxy(d, ng):
    """1.4.2 (L01-3): dọn rác xoá proxy*/am* của dự án đã đóng (mặc định > 3 ngày) → «Sửa chuyên sâu» video cũ ra khung đen.
    Nay: proxy hoặc âm 48k của nguồn chính không còn mà video nguồn còn → dựng lại bằng chính bộ đọc nguồn (v3/doc/proxy.tao, cùng tên,
    cùng cỡ/fps/lọc màu theo máy) rồi đọc lại nguon.json. Nguồn cũng mất → trả nguyên (giao diện báo «chưa có proxy nguồn»)."""
    import chung
    ds = ng.get("nguon") or []
    thieu = [x for x in ds if x.get("vai") == "chinh" and ((x.get("proxy") and not os.path.isfile(x["proxy"]))
                                                            or (x.get("am48") and not os.path.isfile(x["am48"])))]
    if not thieu or not all(x.get("duong") and os.path.isfile(x["duong"]) for x in ds if x.get("vai") == "chinh"):
        return ng
    try:
        import importlib.util
        sp = importlib.util.spec_from_file_location("v3_doc_proxy", os.path.join(APP, "v3", "doc", "proxy.py"))
        proxy = importlib.util.module_from_spec(sp); sp.loader.exec_module(proxy)
        proxy.tao(d, [{"duong": x["duong"], "vai": x.get("vai") or "phu"} for x in ds])
        return chung.doc_json(os.path.join(d, "doc", "nguon.json")) or ng
    except Exception as e:
        print(f"dựng lại proxy cho trình chỉnh sửa chưa được: {type(e).__name__}: {e}", flush=True)
        return ng


def _nen_xem(d, lam_lai=False):
    """1.3.0 — PROXY NỀN cho trình chỉnh sửa: proxy 540p máy đã có, ghép ĐÚNG các mép cắt hiện tại + tiếng gốc. Lớp phủ do engine vẽ
    chồng lên ở trình duyệt. Xuất vẫn dùng video GỐC (nét đủ).
    Nhanh: MỖI ĐOẠN mã hoá riêng (song song, bộ đệm theo đoạn ở dung/xem-doan/) rồi ghép bằng copy — đổi một mép chỉ mã hoá lại đoạn đó
    (~0,4 s thay vì cả video); tiếng ghép riêng từ wav. Tệp ra được giải mã thử trước khi dùng. → đường tệp | None"""
    import hashlib
    from concurrent.futures import ThreadPoolExecutor
    import chung
    ng = chung.doc_json(os.path.join(d, "doc", "nguon.json")) or {}
    ng = _dung_lai_proxy(d, ng)                      # 1.4.2 (L01-3): proxy / âm bị dọn rác xoá → dựng lại từ video nguồn
    px = [(ng.get("chinh") or {}).get("proxy") or ng.get("proxy")] + [x.get("proxy") for x in ng.get("danh_sach") or [] if x.get("vai") == "chinh"][1:]
    am = [(ng.get("chinh") or {}).get("am48") or ng.get("am48")] + [x.get("am48") for x in ng.get("danh_sach") or [] if x.get("vai") == "chinh"][1:]
    px = [p for p in px if p and os.path.isfile(p)]
    am = [a for a in am if a and os.path.isfile(a)]
    if not px:
        return None
    da = DA.doc(d)
    rv = next((r for r in da["ranh"] if r.get("loai") == "video"), None)
    cat = [(int(x.get("nguon", 0)), float(x["vao"]), float(x["dai"])) for x in sorted((rv or {}).get("doan") or [], key=lambda y: float(y["t"]))
           if not x.get("tat")]
    if not cat:
        return None
    # 1.3.0: thứ CSS không xem được (LUT, làm đẹp mặt, lọc giọng) → nướng vào bản xem; sáng/tương phản/bão hoà/ấm lạnh vẫn xem bằng CSS
    kh = chung.doc_json(os.path.join(d, "ke-hoach.json")) or {}
    mvk = kh.get("mau_video") if isinstance(kh.get("mau_video"), dict) else {}
    mau_xem = {k_: mvk[k_] for k_ in ("duong", "cuong_do", "lam_dep", "can_bang") if mvk.get(k_)}
    if mau_xem.get("duong") and not os.path.isfile(mau_xem["duong"]):
        mau_xem.pop("duong")
    ac = da.get("am_chung") or {}
    try:
        from dung import am as _AM
        af = _AM.loc_xu_ly_giong(ac.get("giong_xu_ly"))
    except Exception:
        af = ""
    gdb = float(ac.get("giong_db") or 0) if isinstance(ac.get("giong_db"), (int, float)) else 0.0
    if abs(gdb) > 0.01:
        af += f"volume={gdb:.2f}dB,"
    k = hashlib.sha1(json.dumps([cat, px, am, 4, mau_xem, af]).encode()).hexdigest()[:12]
    thu = os.path.join(d, "dung"); os.makedirs(thu, exist_ok=True)
    ra = os.path.join(thu, f"nen-xem-{k}.mp4")
    if os.path.isfile(ra) and not lam_lai:
        return ra
    n = len(px)
    td = os.path.join(thu, "xem-doan"); os.makedirs(td, exist_ok=True)

    loc_mau, cwd_mau = [], None
    if mau_xem:
        from dung import ghep as _G
        lut_ten = _G._chuan_lut(d, mau_xem.get("duong")) if mau_xem.get("duong") else None
        try:
            hh = int((chung.ffprobe(px[0]) or {}).get("h") or 960)
        except Exception:
            hh = 960
        loc_mau = _G.bo_loc_mau(dict(mau_xem, _ti_le=hh / 1920.0), lut_ten, "[f]", "[v]")
        cwd_mau = os.path.join(d, "cache")

    def doan(sal):
        s, a, l = sal
        p = px[min(s, n - 1)]
        f = os.path.join(td, hashlib.sha1(json.dumps([p, round(a, 3), round(l, 3), 1, mau_xem]).encode()).hexdigest()[:16] + ".mp4")
        if os.path.isfile(f) and not lam_lai:
            return f
        t = _tam(f)
        vf = ["-filter_complex", ";".join(["[0:v]fps=30[f]"] + loc_mau), "-map", "[v]"] if loc_mau else ["-vf", "fps=30"]
        _ffmpeg_chay(["-ss", f"{a:.3f}", "-i", p, "-t", f"{l:.3f}", "-an", *vf, "-c:v", "libx264", "-preset", "ultrafast",
                      "-crf", "30", "-g", "10", "-pix_fmt", "yuv420p", t], cwd=cwd_mau)
        os.replace(t, f)
        return f
    def doan_am(sal):                                # tiếng của đoạn: cắt PCM từ wav (rất nhanh), bộ đệm theo đoạn
        s, a, l = sal
        w = am[min(s, len(am) - 1)]
        f = os.path.join(td, hashlib.sha1(json.dumps([w, round(a, 3), round(l, 3), "am2"]).encode()).hexdigest()[:16] + ".wav")
        if os.path.isfile(f) and not lam_lai:
            return f
        t = _tam(f)
        _ffmpeg_chay(["-ss", f"{a:.3f}", "-i", w, "-t", f"{l:.3f}", "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le", t])   # xem trước: mono 24 kHz (mã hoá nhanh ×3)
        os.replace(t, f)
        return f
    with ThreadPoolExecutor(max(1, min(4, (os.cpu_count() or 2) // 2))) as ex:
        ds = list(ex.map(doan, cat))
        dsa = list(ex.map(doan_am, cat)) if am else []

    def ds_tep(xs, ten):
        f_ = _tam(os.path.join(td, ten))
        with open(f_, "w", encoding="utf-8") as f:
            f.write("".join("file '" + x.replace("\\", "/").replace("'", "'\\''") + "'\n" for x in xs))
        return f_
    ds_tam = [ds_tep(ds, "ds-hinh.txt")]
    vao = ["-f", "concat", "-safe", "0", "-i", ds_tam[0]]
    if dsa:
        ds_tam.append(ds_tep(dsa, "ds-am.txt"))
        vao += ["-f", "concat", "-safe", "0", "-i", ds_tam[1]]
    ra_am = (["-map", "1:a", *(["-af", af.rstrip(",")] if af else []), "-c:a", "aac", "-b:a", "64k"]) if dsa else []
    tam = _tam(ra)
    try:
        _ffmpeg_chay([*vao, "-map", "0:v", *ra_am, "-c:v", "copy", "-movflags", "+faststart", tam])
        if not _lanh(tam):                           # ghép copy có vấn đề (hiếm) → mã hoá lại một lượt cho chắc
            _ffmpeg_chay([*vao, "-map", "0:v", *ra_am, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "30", "-g", "10", "-pix_fmt", "yuv420p",
                          "-movflags", "+faststart", tam])
    finally:
        for f_ in ds_tam:
            try:
                os.remove(f_)
            except OSError:
                pass
    os.replace(tam, ra)
    _bo_cu(thu, "nen-xem-", ra)
    return ra


def _luu(d):
    """trạng thái lưu cho trình chỉnh sửa: còn hoàn tác/làm lại được không + lúc ghi du-an.json"""
    try:
        return {"co_the": DA.co_the(d), "luu_luc": os.path.getmtime(os.path.join(d, "du-an.json"))}
    except Exception:
        return {}


def _dai_anh(d):
    """1.3.0 — dải ảnh khung (một ảnh rộng, mỗi ô = `buoc` giây) lấy từ proxy nền → nền cho đoạn video trên dòng thời gian.
    Cùng khoá với proxy nền (đổi mép cắt → tạo lại). → (đường tệp, số ô, bước giây) | (None, 0, 0)"""
    nx = _nen_xem(d)
    if not nx:
        return None, 0, 0
    k = os.path.basename(nx)[len("nen-xem-"):-4]
    import subprocess as sp
    import chung
    r = sp.run([chung.duong("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", nx], capture_output=True, text=True,
               stdin=sp.DEVNULL, creationflags=0x08000000 if os.name == "nt" else 0, timeout=60)
    dur = float((r.stdout or "0").strip() or 0)
    buoc = max(1.0, round(dur / 300, 1))                   # tối đa ~300 ô
    n = max(1, int(dur / buoc) + 1)
    ra = os.path.join(d, "dung", f"dai-anh-{k}-{buoc}.jpg")
    if not os.path.isfile(ra):
        tam = _tam(ra)
        _ffmpeg_chay(["-i", nx, "-vf", f"fps=1/{buoc},scale=-2:64,tile={n}x1", "-frames:v", "1", "-q:v", "5", tam])
        os.replace(tam, ra)
        _bo_cu(os.path.join(d, "dung"), "dai-anh-", ra)
    return ra, n, buoc


def _song_am(d):
    """1.3.0 — sóng âm tiếng gốc theo dòng thời gian hiện tại: đỉnh mỗi 50 ms (0..255) → vẽ trong rãnh âm của dòng thời gian."""
    import subprocess as sp
    import numpy as np
    import chung
    nx = _nen_xem(d)
    if not nx:
        return None
    k = os.path.basename(nx)[len("nen-xem-"):-4]
    ra = os.path.join(d, "dung", f"song-am-{k}.json")
    if os.path.isfile(ra):
        return json.load(open(ra, encoding="utf-8"))
    r = sp.run([chung.duong("ffmpeg"), "-nostdin", "-v", "error", "-i", nx, "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], capture_output=True,
               stdin=sp.DEVNULL, creationflags=0x08000000 if os.name == "nt" else 0, timeout=300)
    a = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32)
    if not len(a):
        return None
    n = 400                                                 # 50 ms ở 8 kHz
    m = len(a) // n
    dinh = np.abs(a[:m * n]).reshape(m, n).max(axis=1)
    dinh = np.sqrt(dinh / max(1.0, float(np.percentile(dinh, 99.5))))  # căn bậc hai: tiếng nhỏ vẫn thấy
    kq = {"buoc": 0.05, "dinh": [int(v) for v in np.clip(dinh * 255, 0, 255)]}
    with open(ra, "w", encoding="utf-8") as f:
        json.dump(kq, f)
    _bo_cu(os.path.join(d, "dung"), "song-am-", ra)
    return kq


def _ban_xem(d):
    """1.3.0 — bản đã dựng dạng nhẹ (540 px, khoá hình dày) cho «Bản đã dựng» phát/tua mượt; tệp giao nét đủ không đổi."""
    tp = os.path.join(d, "dung", "thanh-pham.mp4")
    if not os.path.isfile(tp):
        return None
    k = f"{int(os.path.getmtime(tp))}-{os.path.getsize(tp)}"
    ra = os.path.join(d, "dung", f"ban-xem-{k}.mp4")
    if os.path.isfile(ra):
        return ra
    tam = _tam(ra)
    _ffmpeg_chay(["-i", tp, "-vf", "scale=540:-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "27", "-g", "10", "-pix_fmt", "yuv420p",
                  "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", tam])
    os.replace(tam, ra)
    _bo_cu(os.path.join(d, "dung"), "ban-xem-", ra)
    return ra


def _am_xem(d):
    """1.3.0: tiếng xem trước khi đang sửa — TIẾNG GỐC theo đúng các mép cắt hiện tại của rãnh video (chưa có nhạc / tiếng động;
    nghe đủ ở «Bản đã dựng»). Lưu dung/am-xem-<băm>.m4a theo danh sách mép, đổi mép thì ghép lại (vài giây)."""
    import hashlib
    import chung
    ng = chung.doc_json(os.path.join(d, "doc", "nguon.json")) or {}
    am = [(ng.get("chinh") or {}).get("am48") or ng.get("am48")]
    am += [x.get("am48") for x in ng.get("danh_sach") or [] if x.get("vai") == "chinh"][1:]
    am = [a for a in am if a and os.path.isfile(a)]
    if not am:
        return None
    da = DA.doc(d)
    rv = next((r for r in da["ranh"] if r.get("loai") == "video"), None)
    cat = [(int(x.get("nguon", 0)), float(x["vao"]), float(x["dai"])) for x in sorted((rv or {}).get("doan") or [], key=lambda y: float(y["t"]))
           if not x.get("tat")]
    if not cat:
        return None
    k = hashlib.sha1(json.dumps([cat, am]).encode()).hexdigest()[:12]
    ra = os.path.join(d, "dung", f"am-xem-{k}.m4a")
    if os.path.isfile(ra):
        return ra
    os.makedirs(os.path.dirname(ra), exist_ok=True)
    for f in os.listdir(os.path.dirname(ra)):                     # chỉ giữ bản mới nhất
        if f.startswith("am-xem-") and f.endswith(".m4a"):
            try:
                os.remove(os.path.join(os.path.dirname(ra), f))
            except OSError:
                pass
    vao = []
    for a in am:
        vao += ["-i", a]
    loc = "".join(f"[{min(s, len(am) - 1)}:a]atrim={a:.3f}:{a + l:.3f},asetpts=PTS-STARTPTS[a{i}];" for i, (s, a, l) in enumerate(cat))
    loc += "".join(f"[a{i}]" for i in range(len(cat))) + f"concat=n={len(cat)}:v=0:a=1[ra]"
    tam = _tam(ra)
    r = subprocess.run([chung.duong("ffmpeg"), "-v", "error", "-y", *vao, "-filter_complex", loc, "-map", "[ra]", "-c:a", "aac", "-b:a", "128k", tam],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
                       creationflags=0x08000000 if os.name == "nt" else 0, timeout=300)
    if r.returncode != 0 or not os.path.isfile(tam):
        raise RuntimeError((r.stderr or "")[-200:])
    os.replace(tam, ra)
    return ra


def _trang_dung(d):
    x = _DUNG.get(d) or {}
    return {k: x.get(k) for k in ("dang", "bat_dau", "xong", "ma", "buoc")} | {"log": (x.get("log") or "")[-3000:]}


def _bia_da_chon(d):
    """bìa chính của lần giao trước (giao/bia-chon.json) — giao lại không tự đổi sang phương án 1"""
    try:
        with open(os.path.join(d, "giao", "bia-chon.json"), encoding="utf-8") as f:
            return int(json.load(f).get("bia") or 1)
    except (OSError, ValueError, TypeError, AttributeError):
        return 1


def _chay_dung(d, giao, bia, viec=""):
    bia = bia or _bia_da_chon(d)
    import khung as K
    x = _DUNG[d]
    env = dict(os.environ, PYTHONUTF8="1", STUDIO_V4="1", QUY_TRINH_PHIEU2=os.path.join(d, ".con-tro-bien-tap"))
    if viec:                                           # GenOS: biết việc → bước giao báo thẻ video lên chat (bản mới hiện ở Bàn dựng, bản cũ được giữ)
        env["STUDIO_VIEC"] = viec
    with open(env["QUY_TRINH_PHIEU2"], "w", encoding="utf-8") as f:
        f.write(d)
    py = sys.executable
    try:
        CAU_ct = CAU.sang_cong_thuc(DA.doc(d))
        with open(os.path.join(d, "cong-thuc.json"), "w", encoding="utf-8") as f:
            json.dump(CAU_ct, f, ensure_ascii=False, indent=1)
        for buoc, args in (("dung", ["v2/st.py", "nhanh", "tron"]),) + ((("giao", ["v2/st.py", "nhanh", "giao", "--bia", str(bia or 1)]),) if giao else ()):
            x["buoc"] = buoc
            for _ in range(60):
                r = subprocess.run([py, *args], cwd=APP, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                   stdin=subprocess.DEVNULL, creationflags=0x08000000 if os.name == "nt" else 0)
                x["log"] = (x.get("log") or "") + (r.stdout or "")[-4000:] + (r.stderr or "")[-1000:]
                if r.returncode != 75:
                    break
            x["ma"] = r.returncode
            if r.returncode != 0:
                break
    except Exception as e:
        x["ma"] = -1; x["log"] = (x.get("log") or "") + f"\n{type(e).__name__}: {e}"
    finally:
        x["dang"] = False; x["xong"] = time.time()
        K.quen(d)
        if x.get("ma") == 0:
            try:                                       # bản đã dựng mới → proxy xem nhẹ chuẩn bị sẵn ở nền
                import lam_nong
                lam_nong.bat_nen(d)
            except Exception:
                pass


def post(h, p, b):
    d = _hop_le(b.get("duong"))
    if not d:
        return h.loi(400, "đường dự án không hợp lệ")
    if p == "/api/v4/nhap-tep":                     # thêm tệp của khách (đường thật từ hộp chọn / tải lên) vào dự án
        return h.json_({"ok": True, "ds": _nhap_tep(d, b.get("tep") or [])})
    if p == "/api/v4/thao-tac":
        cu_da = _dam_bao(d)
        # 1.3.0: người dùng tự chỉnh màu / LUT trong trình chỉnh sửa = cho phép chỉnh màu cho video này (viec.json cho_chinh_mau)
        if any(o.get("op") == "dat" and any(str(k).split(".")[0] == "mau_video" for k in (o.get("dat") or {})) for o in b.get("ops") or []):
            try:
                pv = os.path.join(d, "viec.json")
                v = json.load(open(pv, encoding="utf-8")) if os.path.isfile(pv) else {}
                if not v.get("cho_chinh_mau"):
                    v["cho_chinh_mau"] = True
                    with open(pv, "w", encoding="utf-8") as f:
                        json.dump(v, f, ensure_ascii=False, indent=1)
            except (OSError, ValueError):
                pass
        try:
            moi, so = DA.thuc_hien(d, b.get("ops") or [], boi="nguoi", ghi_chu=str(b.get("ghi_chu") or "")[:200])
        except DA.LoiKhuon as e:
            return h.json_({"ok": False, "loi": str(e)})
        rv = {x["id"] for r in moi["ranh"] if r.get("loai") == "video" for x in r.get("doan") or []}
        cham_video = any((o.get("id") in rv) or str((o.get("ranh") or {}).get("id") if isinstance(o.get("ranh"), dict) else (o.get("ranh") or "")).startswith("r_video")
                         or o.get("op") in ("xoa_doan", "tach_doan")
                         for o in b.get("ops") or [])
        bam = 0
        if cham_video:
            try:
                bam = BAM.bam(d, cu_da, boi="may")
            except Exception as e:
                bam = 0
            if bam:
                moi = DA.doc(d)
        _ghi_so_do(_nhom_sua(b.get("ops")))
        loi = [l for l in _chuan_hoa(d) if l.get("id") != "cat_giua_loi"]
        return h.json_({"ok": True, "so": so, "du_an": moi, "loi_chuan_hoa": loi, "bam_lang": bam, **_luu(d)})
    if p == "/api/v4/hoan-tac":
        moi, so = DA.hoan_tac(d, boi="nguoi")
        if so is None:
            return h.json_({"ok": False, "loi": "không còn gì để hoàn tác"})
        loi = _chuan_hoa(d)
        return h.json_({"ok": True, "hoan_tac_lo": so, "du_an": moi, "loi_chuan_hoa": loi, **_luu(d)})
    if p == "/api/v4/lam-lai":
        moi, so = DA.lam_lai(d, boi="nguoi")
        if so is None:
            return h.json_({"ok": False, "loi": "không còn gì để làm lại"})
        loi = _chuan_hoa(d)
        return h.json_({"ok": True, "lam_lai_lo": so, "du_an": moi, "loi_chuan_hoa": loi, **_luu(d)})
    if p == "/api/v4/dung":
        with _KHOA_CH:
            if (_DUNG.get(d) or {}).get("dang"):
                return h.json_({"ok": False, "loi": "đang dựng dự án này"})
            _DUNG[d] = {"dang": True, "bat_dau": time.time(), "log": "", "ma": None, "buoc": "dung"}
        viec = str(b.get("viec") or "")
        viec = viec if re.fullmatch(r"[0-9A-Za-z_-]{6,64}", viec) else ""
        threading.Thread(target=_chay_dung, args=(d, bool(b.get("giao")), b.get("bia"), viec), daemon=True).start()
        return h.json_({"ok": True})
    return h.loi(404, "không có đường " + p)
