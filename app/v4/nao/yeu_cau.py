# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.3.0 — PHIẾU YÊU CẦU + NGHIỆM THU của MỘT video (tệp `yeu-cau.json` trong thư mục dự án).

AI đọc tin của khách + bộ não kênh rồi LẬP PHIẾU: từng yêu cầu (trích nguyên văn, hiểu là gì, sẽ làm thế nào). Trước khi giao, AI chấm
TỪNG mục (đạt kèm bằng chứng / không làm được vì sao / đã hỏi khách). Máy KHÔNG đọc nghĩa câu chữ của khách và KHÔNG chấm đẹp xấu:
máy chỉ kiểm (a) đã có phiếu và phiếu mới hơn tin khách gần nhất, (b) mục nào cũng đã chấm, (c) mục có SỐ ĐẾM ĐƯỢC thì đối chiếu với
du-an.json (số bìa, có B-roll không, có lớp tách người không, số kiểu chuyển cảnh, phụ đề, nhạc).
"""
import json, os, re, threading, time

TRANG_THAI = ("dat", "khong_lam_duoc", "da_hoi", "khach_rut")
NGUON = ("tin", "bo_nao", "ai")
# các phép đối chiếu máy làm được từ du-an.json — AI khai «mong muốn», máy so với sự thật
KIEM_MAY = {
    "so_bia": "số phương án bìa (so bằng)",
    "so_broll": "số đoạn B-roll / hình chèn (so ≥)",
    "tach_nguoi": "có dùng tách người không: lớp sau người / nền thay (true | false)",
    "so_kieu_chuyen_canh": "số KIỂU chuyển cảnh khác nhau (so ≥)",
    "phu_de": "có phụ đề không (true | false)",
    "nhac": "có nhạc nền không (true | false)",
    "so_chu_sau_nguoi": "số lớp chữ đặt sau người (so ≥)",
}
_KHOA = threading.RLock()


class LoiPhieu(ValueError):
    pass


def duong(d):
    return os.path.join(d, "yeu-cau.json")


def doc(d):
    for p in (duong(d), duong(d) + ".bak"):
        try:
            with open(p, encoding="utf-8") as f:
                o = json.load(f)
            if isinstance(o, dict) and isinstance(o.get("muc"), list):
                return o
        except (OSError, ValueError):
            continue
    return None


def _ghi(d, o):
    p = duong(d)
    tam = f"{p}.{os.getpid()}.{threading.get_ident()}.tmp"
    with open(tam, "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    if os.path.isfile(p):
        try:
            os.replace(p, p + ".bak")
        except OSError:
            pass
    os.replace(tam, p)


def _ma_moi(ds):
    so = [int(m.group(1)) for x in ds for m in [re.fullmatch(r"y(\d+)", str(x.get("id")))] if m]
    return f"y{(max(so) + 1 if so else 1):02d}"


def ghi(d, muc, mo_ho=None, boi="ai"):
    """lập / cập nhật phiếu. `muc`: danh sách mục; mục có `id` trùng mục cũ → cập nhật (giữ lịch sử), không `id` → mục mới.
    Mỗi mục: nguon tin | bo_nao | ai · nguyen_van (bắt buộc với nguồn `tin`: đúng lời khách) · the (mã thẻ, bắt buộc với nguồn `bo_nao`)
    · hieu_la (bắt buộc) · se_lam · kiem_may {loai, muon} (tuỳ, cho mục đếm được). Mục cũ không có trong lần ghi này được GIỮ NGUYÊN
    (yêu cầu của khách không tự biến mất); khách rút yêu cầu → chấm trạng thái `khach_rut`."""
    if not isinstance(muc, list) or not muc:
        raise LoiPhieu("cần `muc` = danh sách ít nhất một yêu cầu")
    with _KHOA:
        cu = doc(d) or {"schema": 1, "tao_luc": time.time(), "muc": [], "mo_ho": [], "lich_su": []}
        theo_id = {m["id"]: m for m in cu["muc"]}
        for i, m in enumerate(muc):
            if not isinstance(m, dict):
                raise LoiPhieu(f"mục {i + 1} phải là object")
            nguon = m.get("nguon") or "tin"
            if nguon not in NGUON:
                raise LoiPhieu(f"mục {i + 1}: `nguon` phải là một trong {NGUON}")
            hieu = str(m.get("hieu_la") or "").strip()
            if not hieu:
                raise LoiPhieu(f"mục {i + 1}: thiếu `hieu_la` (bạn hiểu yêu cầu này là gì — viết cụ thể, kiểm được)")
            nv = str(m.get("nguyen_van") or "").strip()
            if nguon == "tin" and not nv:
                raise LoiPhieu(f"mục {i + 1}: nguồn `tin` cần `nguyen_van` = đúng lời khách (chép nguyên)")
            if nguon == "bo_nao" and not m.get("the"):
                raise LoiPhieu(f"mục {i + 1}: nguồn `bo_nao` cần `the` = mã thẻ nhớ sinh ra yêu cầu này")
            km = m.get("kiem_may")
            if km is not None:
                if not isinstance(km, dict) or km.get("loai") not in KIEM_MAY or "muon" not in km:
                    raise LoiPhieu(f"mục {i + 1}: `kiem_may` = {{loai, muon}} với loai trong {sorted(KIEM_MAY)}")
            moi = {"nguon": nguon, "nguyen_van": nv[:4000], "hieu_la": hieu[:2000], "se_lam": str(m.get("se_lam") or "").strip()[:2000],
                   **({"the": str(m["the"])[:40]} if m.get("the") else {}), **({"kiem_may": {"loai": km["loai"], "muon": km["muon"]}} if km else {}),
                   **({"gia_dinh": str(m["gia_dinh"])[:1000]} if m.get("gia_dinh") else {})}
            mid = str(m.get("id") or "")
            if mid and mid in theo_id:
                x = theo_id[mid]
                if any(x.get(k) != v for k, v in moi.items()):
                    x.update(moi)
                    x["sua_luc"] = time.time()
                    x.pop("trang_thai", None)            # nội dung yêu cầu đổi → phải chấm lại
                    x.pop("chung", None)
            else:
                moi.update(id=_ma_moi(cu["muc"]), tao_luc=time.time())
                cu["muc"].append(moi)
                theo_id[moi["id"]] = moi
        if mo_ho is not None:
            cu["mo_ho"] = [{"cau": str(x.get("cau") or "")[:1000], "gia_dinh": str(x.get("gia_dinh") or "")[:1000]}
                           for x in mo_ho if isinstance(x, dict) and (x.get("cau") or x.get("gia_dinh"))][:40]
        cu["cap_nhat"] = time.time()
        cu.setdefault("lich_su", []).append({"luc": time.time(), "boi": boi, "so_muc": len(cu["muc"])})
        cu["lich_su"] = cu["lich_su"][-60:]
        _ghi(d, cu)
        return cu


def cham(d, ket_qua, giu_mep=None):
    """nghiệm thu: `ket_qua` = [{id, trang_thai, chung}]. `dat` phải kèm `chung` (giây thành phẩm đã soi / tên ảnh / số đo);
    `khong_lam_duoc` và `da_hoi` phải kèm lý do trong `chung`."""
    if (not isinstance(ket_qua, list) or not ket_qua) and not giu_mep:
        raise LoiPhieu("cần `ket_qua` = danh sách {id, trang_thai, chung}")
    ket_qua = ket_qua or []
    with _KHOA:
        cu = doc(d)
        if not cu:
            raise LoiPhieu("chưa có phiếu yêu cầu — gọi `yeu_cau_ghi` trước")
        theo_id = {m["id"]: m for m in cu["muc"]}
        for k in ket_qua:
            m = theo_id.get(str((k or {}).get("id")))
            if not m:
                raise LoiPhieu(f"không có mục {k.get('id') if isinstance(k, dict) else k} trong phiếu")
            tt = k.get("trang_thai")
            if tt not in TRANG_THAI:
                raise LoiPhieu(f"mục {m['id']}: `trang_thai` phải là một trong {TRANG_THAI}")
            ch = str(k.get("chung") or "").strip()
            if not ch:
                raise LoiPhieu(f"mục {m['id']}: thiếu `chung` — đạt thì ghi bằng chứng (giây thành phẩm đã soi, ảnh, số đo); "
                               "không làm được / đã hỏi / khách rút thì ghi lý do")
            m.update(trang_thai=tt, chung=ch[:2000], cham_luc=time.time())
        for g in giu_mep or []:
            if not isinstance(g, dict) or not str(g.get("ly_do") or "").strip():
                raise LoiPhieu("`giu_mep` = [{giay, ly_do}] — ly_do bắt buộc (vì sao giữ mối cắt máy báo lỗi)")
            try:
                gy = round(float(g["giay"]), 2)
            except (KeyError, TypeError, ValueError):
                raise LoiPhieu("`giu_mep[].giay` phải là số giây thành phẩm")
            cu.setdefault("giu_mep", [])
            cu["giu_mep"] = [x for x in cu["giu_mep"] if abs(float(x["giay"]) - gy) > 0.15] + [{"giay": gy, "ly_do": str(g["ly_do"])[:500]}]
        cu["cham_luc"] = time.time()
        _ghi(d, cu)
        return cu


# ───────────────────────────── sự thật đếm được từ du-an.json ─────────────────────────────
def su_that(da, loi_tu=None):
    """các con số máy ĐẾM được từ dự án (không đánh giá). `loi_tu` = danh sách từ của lời (để soi con số trên màn hình có trong lời không)."""
    ranh = da.get("ranh") or []

    def doan(loai=None, pred=None):
        return [x for r in ranh if (loai is None or r.get("loai") in loai) for x in r.get("doan") or []
                if not x.get("tat") and (pred is None or pred(x))]
    video = sorted(doan(("video",)), key=lambda x: float(x.get("t") or 0))
    moi_cat = sum(1 for a, b in zip(video, video[1:])
                  if not (int(a.get("nguon", 0)) == int(b.get("nguon", 0)) and abs(float(a["vao"]) + float(a["dai"]) - float(b["vao"])) < 2e-3))
    dai = sum(float(x.get("dai") or 0) for x in video)
    lop = doan(("chu", "do_hoa", "hinh", "web", "phu_de"))
    sau = [x for x in lop if x.get("sau_nguoi") or (x.get("kieu_dang") or {}).get("sau_nguoi") or (x.get("noi_dung") or {}).get("sau_nguoi")
           or ((x.get("noi_dung") or {}).get("tham_so") or {}).get("sau_nguoi")]
    la_chu = lambda x: x.get("kieu") in ("chu", "khoi", "the")                              # noqa: E731
    la_hinh = lambda x: x.get("kieu") in ("video", "anh", "hinh", "web")                    # noqa: E731
    broll = [x for x in lop if la_hinh(x)]                # B-roll / hình chèn nằm ở rãnh nào cũng tính (AI có thể đặt trong rãnh đồ hoạ)
    nen_moi = da.get("nen_moi") or []
    cc = [c for c in (da.get("chuyen_canh") or []) if isinstance(c, dict)]
    kieu_cc = sorted({str(c.get("kieu")) for c in cc if c.get("kieu")}
                     | {str((x.get("noi_dung") or {}).get("mau")) for x in doan(("do_hoa",)) if x.get("kieu") == "mau"
                        and float(x.get("dai") or 9) <= 1.5 and (x.get("noi_dung") or {}).get("mau")})
    am = doan(("am",))
    bia = (da.get("bia") or {}).get("phuong_an") if isinstance(da.get("bia"), dict) else da.get("bia")
    pd = da.get("phu_de")
    chu_man = []
    for x in lop:
        nd = x.get("noi_dung") or {}
        chu_man.append(" ".join([str(nd.get("text") or "")] + [str(g.get("text") or "") for g in nd.get("dong") or [] if isinstance(g, dict)]))
    so_man = sorted({m for s in chu_man for m in re.findall(r"\d[\d.,]*\d|\d", s)})
    st = {"dai_giay": round(dai, 2), "so_moi_cat": moi_cat, "so_bia": len(bia or []), "so_broll": len(broll),
          "tach_nguoi": bool(sau or nen_moi), "so_lop_sau_nguoi": len(sau), "so_chu_sau_nguoi": sum(1 for x in sau if not la_hinh(x)),
          "so_broll_sau_nguoi": sum(1 for x in sau if la_hinh(x)), "so_doan_nen_thay": len(nen_moi),
          "so_kieu_chuyen_canh": len(kieu_cc), "kieu_chuyen_canh": kieu_cc, "so_lop_chu": sum(1 for x in lop if la_chu(x)),
          "phu_de": bool(pd) and not (isinstance(pd, dict) and pd.get("tat")), "nhac": any(x.get("loai") in ("nhac", "nhac_them") for x in am),
          # 1.4.2 (L05-11): SFX gắn vào lớp (lop.am.vao — cách AI dùng phổ biến) cũng là SFX; trước chỉ đếm đoạn rãnh âm → thẻ ghi 0
          "so_sfx": sum(1 for x in am if x.get("loai") == "sfx") + sum(1 for x in lop if isinstance(x.get("am"), dict) and (x["am"].get("vao") or x["am"].get("ra"))),
          "so_diem_camera": len(da.get("camera") or [])}
    if loi_tu is not None:
        loi = " ".join(str(t.get("w") or "") for t in loi_tu)
        loi = re.sub(r"(?<=\d)\s*([.,-])\s*(?=\d)", lambda m: m.group(1), loi)          # máy nghe chữ hay tách «49 .000», «1 -1»
        chuan = lambda s: re.sub(r"[.,\s]", "", s)                                          # noqa: E731
        so_loi = {chuan(x) for x in re.findall(r"\d[\d.,]*\d|\d", loi)}
        # SỐ ĐO (không chặn): con số viết bằng chữ số trên màn hình mà lời không có dạng chữ số — AI tự đối chiếu (lời có thể đọc số bằng chữ)
        st["so_tren_man_khong_thay_trong_loi"] = [s for s in so_man if chuan(s) not in so_loi]
    return st


def _so_sanh(loai, muon, st):
    co = st.get(loai)
    if loai in ("tach_nguoi", "phu_de", "nhac"):
        return bool(co) == bool(muon), co
    if loai == "so_bia":
        return int(co or 0) == int(muon), co
    return int(co or 0) >= int(muon), co


def kiem_giao(d, da, luc_tin_cuoi=0.0, loi_tu=None):
    """→ (danh sách lý do CHƯA GIAO ĐƯỢC, sự thật). Rỗng = đủ điều kiện giao. Chỉ kiểm ĐỦ MỤC + mục đếm được; không chấm chất lượng."""
    st = su_that(da, loi_tu)
    ph = doc(d)
    if not ph:
        return ["chưa có PHIẾU YÊU CẦU — đọc lại tin của khách + bộ não kênh rồi gọi `yeu_cau_ghi`"], st
    ly = []
    if luc_tin_cuoi and float(ph.get("cap_nhat") or 0) < float(luc_tin_cuoi):
        ly.append("khách đã nhắn thêm SAU lần lập phiếu gần nhất — đọc tin mới rồi cập nhật phiếu bằng `yeu_cau_ghi` (thêm mục mới / sửa mục cũ; "
                  "tin không thêm yêu cầu nào thì ghi lại nguyên phiếu kèm một mục nguồn `ai` nói rõ điều đó)")
    nl = os.path.join(d, "dung", "nghe-lai.json")       # 1.3.0 (B6): lỗi vật lý ở mối cắt do máy nghe lại thành phẩm
    tp = os.path.join(d, "dung", "thanh-pham.mp4")
    try:
        with open(nl, encoding="utf-8") as f:
            ng = json.load(f)
        if os.path.isfile(tp) and abs(float(ng.get("ban") or 0) - round(os.path.getmtime(tp), 2)) < 0.05:
            giu = [float(x["giay"]) for x in ph.get("giu_mep") or []]
            for x in ng.get("loi_vat_ly") or []:
                if not any(abs(float(x["giay"]) - g) <= 0.15 for g in giu):
                    ly.append(f"mối cắt giây {x['giay']}: {x['loai']} — {x['chi_tiet'][:200]} (sửa mép rồi `dung` lại, hoặc nghe/soi kỹ rồi ghi "
                              "lý do giữ bằng `nghiem_thu` → `giu_mep`)")
    except (OSError, ValueError):
        pass
    for m in ph["muc"]:
        if m.get("trang_thai") not in TRANG_THAI:
            ly.append(f"mục {m['id']} «{(m.get('nguyen_van') or m.get('hieu_la'))[:80]}» chưa nghiệm thu")
            continue
        km = m.get("kiem_may")
        if km and m["trang_thai"] == "dat":
            ok, co = _so_sanh(km["loai"], km["muon"], st)
            if not ok:
                ly.append(f"mục {m['id']} chấm ĐẠT nhưng máy đếm được {km['loai']} = {json.dumps(co, ensure_ascii=False)} "
                          f"(mong muốn {json.dumps(km['muon'], ensure_ascii=False)}) — sửa video hoặc chấm lại cho đúng")
    if st.get("tach_nguoi"):
        xin = any((m.get("kiem_may") or {}).get("loai") == "tach_nguoi" and (m.get("kiem_may") or {}).get("muon")
                  and m.get("nguon") in ("tin", "bo_nao") for m in ph["muc"])
        if not xin:
            ly.append("video đang TÁCH NGƯỜI (lớp sau người / nền thay) nhưng phiếu không có yêu cầu nào của khách hay bộ não kênh xin việc đó — "
                      "chỉ tách người khi được yêu cầu rõ: bỏ tách người rồi `dung` lại, hoặc nếu khách đã xin thì thêm mục phiếu (nguồn tin / "
                      "bộ não, trích nguyên văn) có kiem_may tach_nguoi = true")
    return ly, st


def tom_tat(d):
    """một khối ngắn nhắc phiếu (chèn vào kết quả `dung` — phiên dài tới đâu thì yêu cầu vẫn nằm trước mắt AI)"""
    ph = doc(d)
    if not ph:
        return "PHIẾU YÊU CẦU: CHƯA CÓ — lập bằng `yeu_cau_ghi` (bắt buộc trước khi dựng)."
    ra = [f"PHIẾU YÊU CẦU ({len(ph['muc'])} mục) — video này phải đáp ứng ĐỦ:"]
    for m in ph["muc"]:
        tt = m.get("trang_thai") or "chưa chấm"
        ra.append(f"- {m['id']} [{tt}] «{(m.get('nguyen_van') or '').strip() or m.get('hieu_la')}» → hiểu là: {m.get('hieu_la')}")
    for x in ph.get("mo_ho") or []:
        ra.append(f"- (mơ hồ) {x.get('cau')} → giả định: {x.get('gia_dinh')}")
    return "\n".join(ra)


def dem(d):
    ph = doc(d) or {"muc": []}
    dat = sum(1 for m in ph["muc"] if m.get("trang_thai") == "dat")
    return {"dat": dat, "chua": len(ph["muc"]) - dat, "tong": len(ph["muc"])}
