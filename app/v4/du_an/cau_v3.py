# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.3.0 — CẦU giữa tệp dự án mới (du-an.json, dòng thời gian) và công thức engine dựng v3 (cong-thuc.json).

Vì sao có cầu: engine dựng v3 (Skia + ffmpeg) đã chín; trong lúc bộ dựng TypeScript (CanvasKit) làm xong, du-an.json được DỊCH
sang cong-thuc.json để dựng bằng engine cũ. Từ điển lớp giữ NGUYÊN từ vựng v3 (kieu, noi_dung, kieu_dang, vi_tri, anim, z, am,
ne_mat, sau_nguoi…) — chỉ đổi t0/t1 → t/dai và chia vào rãnh. Nhờ đó cầu là phép dịch máy móc, hai chiều, không mất trường.

Ánh xạ:
  rãnh `video` (vai "chinh")   ⇄ cong-thuc.cat [{src, a, b}]   (đoạn: nguon=src, vao=a, dai=b−a, t = giây thành phẩm cộng dồn)
  rãnh lớp (chu/do_hoa/hinh/web) ⇄ cong-thuc.lop              (đoạn = lớp v3, t=t0, dai=t1−t0; `_thu_tu` giữ thứ tự gốc)
  rãnh `am`                    ⇄ cong-thuc.am.nhac / nhac_them / sfx / loi_doc  (đoạn {loai, am:{trường gốc}, t, dai})
  trường dự án                 ⇄ y_do, ghi_chu, khung, phong_cach, phu_de, nen_moi, camera, chuyen_canh, mau_video, xuat, bia,
                                  nhip, cat_tu_dong, am_chung (= am trừ 4 danh sách trên), v3_khac (khoá lạ — giữ nguyên, không mất)
"""
import copy, json, os

import du_an as DA

RANH_THEO_KIEU = {"chu": "chu", "khoi": "chu", "the": "chu", "mau": "do_hoa", "duong": "do_hoa", "py": "do_hoa",
                  "hinh": "hinh", "video": "hinh", "web": "web"}
TEN_RANH = {"chu": "Chữ", "do_hoa": "Đồ hoạ", "hinh": "Hình / B-roll", "web": "Lớp tự do", "am": "Âm thanh", "video": "Video chính"}
TRUONG_DU_AN = ("y_do", "ghi_chu", "phong_cach", "phu_de", "nen_moi", "camera", "chuyen_canh", "mau_video", "xuat", "bia",
                "nhip", "cat_tu_dong")
DS_AM = ("nhac", "nhac_them", "sfx", "loi_doc")


def _r(x, n=4):
    return round(float(x), n)


# ───────────────────────────── công thức v3 → du-an.json (di trú / khởi tạo) ─────────────────────────────
def tu_cong_thuc(ct, cat_that=None, ten="", kenh=None, khung=None, fps=30, nguon=None, dur=None):
    """ct = cong-thuc.json; cat_that = ke-hoach.json["cat"] hoặc cat-de-xuat (khi công thức bỏ `cat`); nguon = viec.json["nguon"]."""
    ct = copy.deepcopy(ct or {})
    kh = ct.get("khung") or khung or [1080, 1920]
    d = DA.moi(ten or "du-an", khung=kh, fps=fps, kenh=kenh)
    d["nguon"] = [dict(n, id=i) for i, n in enumerate(nguon or [])]
    for k in ("camera", "mau", "bia", "y_do"):               # khung trống của dự án mới — dự án di trú chỉ có trường công thức có
        if k not in ct:
            d.pop(k, None)
    if "khung" in ct:
        d["khung_cong_thuc"] = True                  # AI từng ghi khung → dựng đúng khung đó
    # video chính
    cat = ct.get("cat") if ct.get("cat") else (cat_that or [])
    t, doan = 0.0, []
    for i, c in enumerate(cat):
        a, b = float(c["a"]), float(c["b"])
        doan.append({"id": f"v{i + 1}", "nguon": int(c.get("src", 0)), "vao": _r(a), "dai": _r(b - a), "t": _r(t)})
        t += b - a
    d["ranh"].append({"id": "r_video", "loai": "video", "ten": TEN_RANH["video"], "vai": "chinh", "doan": doan,
                      "tu_cong_thuc": bool(ct.get("cat"))})
    # lớp
    nhom = {}
    for k, l in enumerate(ct.get("lop") or []):
        x = copy.deepcopy(l)
        t0, t1 = float(x.pop("t0", 0)), float(x.pop("t1", 0))
        x["t"], x["dai"] = _r(t0), _r(max(t1 - t0, 0.001))
        x["id"] = str(x.get("id") or f"l{k + 1}")
        x["_thu_tu"] = k
        loai = RANH_THEO_KIEU.get(x.get("kieu"), "do_hoa")
        nhom.setdefault(loai, []).append(x)
    for loai in ("hinh", "do_hoa", "web", "chu"):
        if loai in nhom:
            d["ranh"].append({"id": f"r_{loai}", "loai": loai, "ten": TEN_RANH[loai], "doan": nhom[loai]})
    # âm
    am = copy.deepcopy(ct.get("am") or {})
    doan_am, tong = [], float(dur or t or 0)
    for k in DS_AM:                                  # danh sách rỗng / null → giữ nguyên ở am_chung (không thành đoạn)
        if k in am and not am[k]:
            am["_giu_" + k] = am.pop(k)
    nh = am.pop("nhac", None)
    if isinstance(nh, dict) and nh:
        tu, den = nh.get("tu"), nh.get("den")
        doan_am.append({"id": "a_nhac", "loai": "nhac", "am": nh, "t": _r(tu or 0), "dai": _r(max((den if den is not None else tong) - (tu or 0), 0.1)),
                        "ca_video": tu is None and den is None})
    for i, x in enumerate(am.pop("nhac_them", None) or []):
        doan_am.append({"id": f"a_nt{i + 1}", "loai": "nhac_them", "am": x, "t": _r(x.get("tu", 0)), "_thu_tu": i,
                        "dai": _r(max(float(x.get("den", tong)) - float(x.get("tu", 0)), 0.1))})
    for i, x in enumerate(am.pop("sfx", None) or []):
        doan_am.append({"id": f"a_s{i + 1}", "loai": "sfx", "am": x, "t": _r(x.get("t", 0)), "dai": _r(float(x.get("dai") or 1.0)), "_thu_tu": i})
    for i, x in enumerate(am.pop("loi_doc", None) or []):
        tu = float(x.get("tu", 0))
        doan_am.append({"id": f"a_ld{i + 1}", "loai": "loi_doc", "am": x, "t": _r(tu), "_thu_tu": i,
                        "dai": _r(max(float(x["den"]) - tu, 0.1)) if x.get("den") is not None else 1.0})
    if doan_am:
        d["ranh"].append({"id": "r_am", "loai": "am", "ten": TEN_RANH["am"], "doan": doan_am})
    if am:
        d["am_chung"] = am
    for k in TRUONG_DU_AN:
        if k in ct:
            d[k] = ct[k]
    da_biet = set(TRUONG_DU_AN) | {"lop", "cat", "am", "khung"}
    khac = {k: v for k, v in ct.items() if k not in da_biet}
    if khac:
        d["v3_khac"] = khac
    return d


# ───────────────────────────── du-an.json → công thức v3 (để dựng) ─────────────────────────────
def sang_cong_thuc(d):
    ct = {}
    if d.get("khung_cong_thuc"):
        ct["khung"] = [d["khung"]["w"], d["khung"]["h"]]
    for k in TRUONG_DU_AN:
        if k in d and not (k == "y_do" and d[k] == ""):
            ct[k] = copy.deepcopy(d[k])
    lop, am = [], copy.deepcopy(d.get("am_chung") or {})
    # 1.3.0: dự án cũ có thể còn danh sách nhạc / SFX trong am_chung (dạng object) → đưa về cùng dạng (thứ tự, t, object) với đoạn của
    # rãnh âm, để danh sách cuối KHÔNG trộn object với tuple (lỗi «am.sfx[k]: phải là object» khi người thêm tiếng động)
    for k in ("nhac_them", "sfx", "loi_doc"):
        if isinstance(am.get(k), list):
            am[k] = [(-1, float(a.get("t", a.get("tu", 0)) or 0), a) for a in am[k] if isinstance(a, dict)]
    for r in d.get("ranh") or []:
        loai = r.get("loai")
        doan = sorted(r.get("doan") or [], key=lambda x: float(x.get("t", 0)))
        if loai == "video" and r.get("vai", "chinh") == "chinh":
            ct["cat"] = [{"src": int(x.get("nguon", 0)), "a": _r(x["vao"]), "b": _r(float(x["vao"]) + float(x["dai"]) * float(x.get("toc_do", 1.0)))}
                         for x in doan if not x.get("tat")]
        elif loai == "am":
            for x in doan:
                if x.get("tat"):
                    continue
                a = copy.deepcopy(x.get("am") or {})
                t, dai = float(x.get("t", 0)), float(x.get("dai", 0))
                if x.get("loai") == "nhac":
                    goc_am = x.get("am") or {}
                    if not x.get("ca_video"):
                        if "tu" in goc_am or abs(t) > 1e-6:
                            a["tu"] = _r(t)
                        if "den" in goc_am:
                            a["den"] = _r(t + dai)
                    am["nhac"] = a
                elif x.get("loai") == "nhac_them":
                    a["tu"], a["den"] = _r(t), _r(t + dai)
                    am.setdefault("nhac_them", []).append((x.get("_thu_tu", 10 ** 6), t, a))
                elif x.get("loai") == "sfx":
                    a["t"] = _r(t)
                    if x.get("cat_dai") or "dai" in (x.get("am") or {}):
                        a["dai"] = _r(dai)
                    am.setdefault("sfx", []).append((x.get("_thu_tu", 10 ** 6), t, a))
                elif x.get("loai") == "loi_doc":
                    a["tu"] = _r(t)
                    if "den" in (x.get("am") or {}) or x.get("cat_dai"):
                        a["den"] = _r(t + dai)
                    am.setdefault("loi_doc", []).append((x.get("_thu_tu", 10 ** 6), t, a))
        elif loai in ("chu", "do_hoa", "hinh", "web", "phu_de"):
            for x in doan:
                if x.get("tat"):
                    continue
                l = copy.deepcopy(x)
                t, dai = float(l.pop("t", 0)), float(l.pop("dai", 0))
                l.pop("tat", None)
                l["t0"], l["t1"] = _r(t), _r(t + dai)
                if "z" not in l and r.get("z") is not None:
                    l["z"] = r["z"]
                lop.append(l)
    lop.sort(key=lambda l: (l.get("_thu_tu", 10 ** 6), l["t0"]))
    for l in lop:
        l.pop("_thu_tu", None)
    for k in list(am):
        if k.startswith("_giu_"):
            am[k[5:]] = am.pop(k)
    for k in ("nhac_them", "sfx", "loi_doc"):
        if isinstance(am.get(k), list) and am[k] and all(isinstance(x, tuple) for x in am[k]):
            am[k] = [a for _, _, a in sorted(am[k], key=lambda x: (x[0], x[1]))]
    if lop:
        ct["lop"] = lop
    if am:
        ct["am"] = am
    for k, v in (d.get("v3_khac") or {}).items():
        ct.setdefault(k, copy.deepcopy(v))
    return ct


# ───────────────────────────── khởi tạo từ thư mục dự án v3 (sau `nhanh doc`) ─────────────────────────────
def _doc(p, mac=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return mac


def tu_thu_muc(thu_muc, kenh=None):
    """dự án v3 có sẵn → du-an.json. Có cong-thuc.json → di trú đúng công thức (cat thật lấy ở ke-hoach.json);
    chưa có (vừa đọc xong) → khởi tạo rãnh video từ đề xuất cắt của máy (doc/cat-de-xuat.json)."""
    v = _doc(os.path.join(thu_muc, "viec.json"), {}) or {}
    ct = _doc(os.path.join(thu_muc, "cong-thuc.json"))
    kh = _doc(os.path.join(thu_muc, "ke-hoach.json"), {}) or {}
    cat_that = kh.get("cat")
    if not cat_that:
        de = _doc(os.path.join(thu_muc, "doc", "cat-de-xuat.json"), {}) or {}
        cat_that = [{"src": int(g.get("src", 0)), "a": g["a"], "b": g["b"]} for g in de.get("giu") or []]
    d = tu_cong_thuc(ct or {}, cat_that=cat_that, ten=v.get("ten") or os.path.basename(thu_muc), kenh=kenh or v.get("ho_so"),
                     khung=v.get("khung") or kh.get("khung"), fps=v.get("fps") or kh.get("fps") or 30, nguon=v.get("nguon"),
                     dur=kh.get("dur"))
    if not ct:
        d["ranh"][0]["tu_cong_thuc"] = True          # cắt đề xuất của máy đã chép vào dòng thời gian → từ đây là cắt của dự án
    return d
