# -*- coding: utf-8 -*-
"""TỪ ĐIỂN CÔNG CỤ ĐỘNG cho AI (thay cho in nguyên ai/cheat_sheet.md):
tu_dien(khung=(W, H)) -> str = phần cố định (cheat_sheet.md, điền đúng KHUNG + VÙNG AN TOÀN của khung này) + DANH MỤC MẪU sinh từ
dung.mau.danh_sach() (nhóm theo `nhom`, mỗi mẫu một dòng: id · tên · tham số chính · hợp nghĩa) + hợp đồng lớp `web` (dung.web.tu_dien_web()).
Tổng ≤ 9.000 ký tự: thiếu chỗ thì rút gọn danh mục theo bậc (bỏ hợp nghĩa → bớt tham số → chỉ id + tên).
tu_dien_gon(khung, phan=("Lớp", "anim", "am"), toi_da=TOI_DA_GON) -> str: CHỈ các mục cheat_sheet được chọn (lượt 2 tiếp phiên, không gửi lại 9.000 ký tự).
python_studio() -> đường Python .venv của Studio (1.2.23 K-12: mọi lệnh dặn AI dùng đường này, không `python` trần — macOS không có
    lệnh `python`, Windows hay là lối tắt Microsoft Store). cheat_sheet.md ghi `{PY}`, _co_dinh thay bằng đường thật.
che_lop_duoi(the, tham_so=None) -> (bool, khoá_tắt|None): mẫu vẽ lại CẢ KHUNG từ hình bên dưới nó (chuyển cảnh biến dạng, màn hình
    lồng…) — engine cấp khung ĐÃ GHÉP mọi lớp z thấp hơn, các lớp đó biến dạng cùng (1.2.23 H-01/H-01b đợt 2). Đọc ĐÚNG khai báo của thẻ
    (`che_lop_duoi`, `che_khi`) — cùng nguồn với dung.lop.che_lop_duoi_cua; dùng để đánh dấu [che] trong danh mục.
    "<Python của Studio>" v3/ai/tu_dien.py [W H]      → in ra (kèm số ký tự ở stderr)
    "<Python của Studio>" v3/ai/tu_dien.py --gon [W H] → bản rút gọn lượt 2
    "<Python của Studio>" v3/ai/tu_dien.py --mau <id>  → thẻ một mẫu"""
import os, sys

AI = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(AI)
if V3 not in sys.path:
    sys.path.insert(0, V3)

TOI_DA = 27000           # lượt 1 gửi một lần; lượt 2 tiếp phiên chỉ gửi tu_dien_gon (≤ TOI_DA_GON)
#                         1.2.23 (H-06/H-12): 22000 làm danh mục mẫu chỉ còn ~950 ký tự → bị cắt còn 2/8 nhóm, IM LẶNG (dòng "### …" không
#                         được đếm là mẫu bị bỏ) — AI không thấy 70+ mẫu và các tham số BẮT BUỘC. 27000 đủ bậc "id + tên" mọi nhóm (bậc 4 = chỉ id vẫn đủ mọi nhóm).
TOI_DA_GON = 10000         # R2: đủ 3 mục Lớp + anim + am (1.2.23 X-LOIDOC: dòng `am.loi_doc`; lô 2: mẫu [che]/vi_tri, am.lap_tieng, lệnh Python venv — 8500 cắt mất dòng Kho)
TEN_NHOM = {"canh": "cảnh (toàn khung, cảnh trám)", "the": "thẻ / khối thông tin", "chu": "chữ hiệu ứng", "do_hoa": "đồ hoạ chỉ dẫn",
            "giao_dien": "giao diện giả", "chen": "chèn / khung", "chuyen_canh": "chuyển cảnh", "khung": "khung / lớp phủ"}
_BO_THAM_SO = {"tong_mau", "mau", "mau2", "font", "font_tieu_de", "co", "dam", "mau_chu", "hoa", "kieu_nen", "anh_nen", "do_toi",
               "ti_le_chu", "phong", "le", "bong", "gian", "day", "ve", "tre", "nhip", "bat_dau", "le_ngang", "le_doc"}       # tham số kiểu dáng chung — không lặp mỗi dòng

def python_studio():
    """Python .venv của Studio (Scripts/python.exe Windows, bin/python macOS); không có venv → Python đang chạy. Dùng kho.goi_video nếu nạp được."""
    try:
        from kho.goi_video import python_studio as _ps
        return _ps()
    except Exception:
        app = os.path.dirname(V3)
        p = os.path.join(app, ".venv", "Scripts", "python.exe") if os.name == "nt" else os.path.join(app, ".venv", "bin", "python")
        return p if os.path.isfile(p) else sys.executable


def che_lop_duoi(the, tham_so=None):
    """→ (che, khoá_tắt). che = thẻ khai `che_lop_duoi=True`: mẫu vẽ lại cả khung từ hình bên dưới nó — engine (dung._ghep_duoi +
    lop.Ctx.lay_nen) cấp khung ĐÃ GHÉP video gốc + mọi lớp z thấp hơn, nên các lớp đó biến dạng / thu nhỏ CÙNG mẫu; lớp z cao hơn nằm
    trên, không biến dạng theo. khoá_tắt = `che_khi` của thẻ: tham số mà ≤ 0 / bỏ trống thì mẫu chỉ phủ trong suốt (None nếu thẻ không khai).
    tham_so=None: chỉ xét thẻ (danh mục) — mẫu có che_khi vẫn tính là [che]. Có tham_so: cùng luật dung.lop.che_lop_duoi_cua
    (mặc định của thẻ + tham số; thiếu → không; số ≤ 0 → không; rác → có).
    1.2.23 (H-01 đợt 2): bỏ hai bảng tay CHE_KHI_THAM_SO / CHE_CHUA_KHAI — thẻ là nguồn sự thật duy nhất (mọi mẫu che đã tự khai)."""
    the = the or {}
    if the.get("che_lop_duoi") is not True:
        return False, None
    k = the.get("che_khi") or None
    if not k or tham_so is None:
        return True, k
    p = dict(the.get("mac_dinh") or {})
    p.update(tham_so if isinstance(tham_so, dict) else {})
    x = p.get(k)
    if x is None:
        return False, k
    try:
        return float(str(x).replace(",", ".").strip().rstrip("px").strip()) > 0, k
    except (TypeError, ValueError):
        return True, k


KHO_VIDEO = ("## KHO CHO VIDEO NÀY — TRƯỚC khi viết: MỞ ảnh doc/kho-video.jpg + đọc doc/kho-video.json (BẢNG SỐ ĐO của kho, máy không chọn hộ). "
             "`kho` = có gì/bao nhiêu; `sfx` = dict theo CHỮ KÝ vật lý (it_dung|bat_kho|bat_ngan|dang|cao|tram|chuoi|nhieu|ngan|dai), mỗi mục có `chu_ky` "
             "(cao/trầm · bật ngay/dâng dần · dài · ngân/khô · chuỗi · nhiễu/âm sắc · dB) và `da_dung` (số video trên máy này đã dùng — số đếm, không phải lời khuyên) "
             "→ chọn id theo ý đồ của bạn ở từng chỗ. Hoặc ghi TÍNH CHẤT TIẾNG bằng lời / từ tượng thanh Việt (\"tinh chuông cao trong ngắn ngân\", \"bùm trầm\", "
             "\"vút dài\", \"tách khô\", \"bíp\", \"rè\") → máy tra cả kho theo số đo, trả top-5 kèm số đo (diem, diem_td, khop, chu_ky, da_dung, dur) vào "
             "ke-hoach.json (tra_kho[].ung_vien), dựng bằng top-1 (máy xếp theo điểm, KHÔNG tự đẩy tệp ít/nhiều dùng — `da_dung` để bạn chọn; "
             "kênh muốn tránh lặp / giữ tiếng quen → am.lap_tieng). "
             "Tra thêm bằng lệnh: `\"{PY}\" v2/st.py kho sfx \"<tính chất>\"` (in 8 tệp + chữ ký + đã dùng). "
             "Vẫn ghi được TÊN NHÓM = khoá chữ ký trong bảng → máy xoay vòng tệp trong nhóm.")
#   KHO_VIDEO có `{PY}` → tu_dien() thay bằng python_studio() như cheat_sheet


def _vung_an_toan_md(W, H):
    try:
        import chung
        v = chung.vung_an_toan(W, H)
        return (f"Vùng an toàn khung {W}×{H} (máy chặn ngoai_vung_an_toan, trừ lớp toàn khung): trên {v['tren']}, dưới {v['duoi']}, "
                f"trái {v['trai']}, phải {v['phai']} (tỉ lệ cạnh khung).")
    except Exception:
        return f"Vùng an toàn: theo khung {W}×{H} (chung.vung_an_toan)."


def _co_dinh(W, H):
    try:
        with open(os.path.join(AI, "cheat_sheet.md"), encoding="utf-8") as f:
            s = f.read().strip()
    except Exception:
        s = "# Từ điển công cụ — cong-thuc.json {KHUNG} {VUNG_AN_TOAN}"
    khung = f"Khung của việc này: {W}×{H} ({'dọc' if H > W else 'ngang' if W > H else 'vuông'}); toạ độ 0..1 tính theo khung này."
    return s.replace("{KHUNG}", khung).replace("{VUNG_AN_TOAN}", _vung_an_toan_md(W, H)).replace("{PY}", python_studio())


def _ds_mau():
    """danh_sach() + `che` (H-01: thẻ khai che_lop_duoi — vẽ lại cả khung từ hình đã ghép lớp dưới) + `bat_buoc` (H-06/H-12/I-02: tham số mà mô tả ghi BẮT BUỘC —
    sinh từ thẻ, không giữ danh sách tay) + `bat_buoc_khi` (BẮT BUỘC có điều kiện "… khi …")"""
    try:
        from dung import mau as M
        ds = M.danh_sach()
    except Exception:
        return []
    for m in ds:
        try:
            the = (M.lay(m.get("id")) or {}).get("the") or m
        except Exception:
            the = m
        m["che"] = che_lop_duoi(the)[0]
        bb, bk = [], []
        for k, v in (m.get("tham_so") or {}).items():
            v = str(v)
            if "BẮT BUỘC" not in v:
                continue
            sau = v.split("BẮT BUỘC", 1)[1][:60].lower()
            (bk if sau.lstrip(" :—-(").startswith("khi") else bb).append(k)
        m["bat_buoc"], m["bat_buoc_khi"] = bb, bk
    return ds


def _dong(m, bac):
    """bac 0: tên + tham số chính + hợp nghĩa · 1: tên + ≤3 tham số · 2: tên + 1 hợp nghĩa · 3: chỉ tên"""
    mid = str(m.get("id") or "").replace("mau.", "", 1)
    ten = str(m.get("ten") or "")
    if bac >= 2 and " (" in ten:            # gọn: bỏ phần giải thích trong ngoặc
        ten = ten.split(" (")[0]
    if bac >= 3 and len(ten) > 24:
        ten = ten[:23].rstrip() + "…"
    co = []
    if m.get("toan_khung"):
        co.append("K")
    if m.get("che"):
        co.append("che")
    if not m.get("dong", True) and bac < 3:
        co.append("tĩnh")
    bb = [str(x) for x in (m.get("bat_buoc") or m.get("tham_so_bat_buoc") or [])]
    bk = [str(x) for x in (m.get("bat_buoc_khi") or [])]
    sao = "*" if (bb or bk) and bac >= 2 else ""          # bậc gọn không in tham số → đánh dấu id có tham số bắt buộc
    dau = f"- {mid}" + (f"[{','.join(co)}]" if co else "") + sao + f" {ten}"
    can = [k for k in (m.get("tham_so") or {}) if k in bb or k in bk]
    if m.get("nhom") == "canh":                       # tong_mau/kieu_nen/do_toi của cảnh trám đã nêu chung ở đầu danh mục
        can = [k for k in can if k not in ("tong_mau", "kieu_nen", "do_toi")]
    ts = can + [k for k in (m.get("tham_so") or {}) if k not in _BO_THAM_SO and k not in can]
    ts = [("*" + k if k in bb else "+" + k if k in bk else k) for k in ts]
    hn = [str(x) for x in (m.get("hop_nghia") or [])]
    if bac == 0:
        return dau + (f" · {', '.join(ts[:6])}" if ts else "") + (" · ≈ " + ", ".join(hn[:2]) if hn else "")
    if bac == 1:
        return dau + (f" · {', '.join(ts[:3])}" if ts else "")
    if bac == 2:
        return dau + (" · ≈ " + hn[0] if hn else "")
    return dau


def _id_gon(m):
    """bậc 4: id + [K,che] + * (có tham số bắt buộc)"""
    co = [x for x, c_ in (("K", m.get("toan_khung")), ("che", m.get("che"))) if c_]
    return (str(m.get("id")).replace("mau.", "", 1) + (f"[{','.join(co)}]" if co else "")
            + ("*" if m.get("bat_buoc") or m.get("bat_buoc_khi") else ""))


def danh_muc_mau(bac=0):
    """bac 0..3: một dòng mỗi mẫu (càng cao càng gọn) · 4: các id liền một dòng mỗi nhóm"""
    ds = _ds_mau()
    if not ds:
        return ""
    nhom = {}
    for m in ds:
        nhom.setdefault(m.get("nhom") or "khac", []).append(m)
    dong = [f"## DANH MỤC MẪU ({len(ds)}) — kieu \"mau\", noi_dung{{mau:\"mau.<id>\",tham_so}}. Chi tiết (mô tả + kiểu/miền từng tham số): "
            f"`\"{python_studio()}\" v3/ai/tu_dien.py --mau <id>`",
            "[K]=toàn khung. [che]=mẫu vẽ lại CẢ KHUNG từ hình bên dưới nó (biến dạng / thu nhỏ): máy ghép video gốc + mọi lớp z thấp hơn "
            "(b-roll, ảnh, chữ, thẻ) rồi biến dạng CÙNG; lớp z cao hơn nằm trên, không biến dạng theo. "
            "*tham số = BẮT BUỘC, +tham số = BẮT BUỘC khi có điều kiện, id* = mẫu có tham số bắt buộc (xem `--mau <id>`): thiếu → thieu_truong, máy không tự chọn.",
            "Tham số chung: mau/mau2 (vai|#hex), font, co, nhip, bat_dau. Cảnh trám (nhóm cảnh): tong_mau toi|sang|kinh + kieu_nen toan|noi|trong "
            "BẮT BUỘC; do_toi (0..1) BẮT BUỘC khi kieu_nen noi hoặc có anh_nen; tuỳ chọn mau_bang, bong_the, luoi_nen, quang_nen, toi_mep "
            "(bỏ = không có). Mẫu khác có tong_mau/kieu_nen: xem dấu * / `--mau <id>`. Mẫu không [K] PHẢI ghi vi_tri.x,y (so_voi khung; thiếu → "
            "thieu_truong); vi_tri.w,h bỏ = quyết định vi_tri.hop_mac_dinh.mau. Mẫu chuyển cảnh: anim vào/ra bỏ = none (mẫu tự lo đường cong). "
            "go-theo-loi/phu-de-chay/karaoke-nen: bỏ moc → máy lấy mốc từ lời.",
            "Mọi mẫu chữ nhận le_ngang/le_doc (px lề) và bong (0..1 | list bóng như lớp chu | 0); chu-3d thêm phong_vao, tho. Mẫu KHÔNG gợi ý tiếng: "
            "am.vao/ra ghi id kho hoặc tính chất tiếng."]
    for n in sorted(nhom):
        ms = sorted(nhom[n], key=lambda x: str(x.get("id")))
        if bac >= 4:
            dong.append(f"### {TEN_NHOM.get(n, n)}: " + " · ".join(_id_gon(m) for m in ms))
        else:
            dong.append(f"### {TEN_NHOM.get(n, n)}")
            dong += [_dong(m, bac) for m in ms]
    return "\n".join(dong)


def _cu_phap(v, sau=0):
    """giá trị ví dụ → CHỈ cú pháp (chỗ điền theo kiểu), không giá trị mẫu (I-02/H-07: studio trắng — lời dặn chỉ kiểu + miền)"""
    if sau > 4:
        return "<…>"
    if isinstance(v, bool):
        return "<true|false>"
    if isinstance(v, (int, float)):
        return "<số>"
    if isinstance(v, str):
        return "<chuỗi>"
    if isinstance(v, dict):
        return {str(k): _cu_phap(x, sau + 1) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        if not v:
            return []
        dau = _cu_phap(v[0], sau + 1)
        return [dau, "…"] if len(v) > 1 else [dau]
    return "<…>"


def chi_tiet_mau(mid):
    """thẻ một mẫu cho AI: mô tả, tham số (kiểu + miền), tham số BẮT BUỘC, tham số mẫu tự có khi bỏ trống (CHỈ tên khoá — không in giá trị:
    I-02), hộp, cú pháp tham_so (từ vi_du, giá trị thay bằng chỗ điền). Không in `xem_truoc` (chỉ cho ảnh bảng mẫu) và không còn sfx_goi_y (H-07)."""
    import json
    mid = mid if mid.startswith("mau.") else "mau." + mid
    for m in _ds_mau():
        if m.get("id") == mid:
            nhan = [x for x, c_ in (("toàn khung", m.get("toan_khung")),
                                    ("vẽ lại cả khung từ hình đã ghép video gốc + lớp z thấp hơn — các lớp đó biến dạng cùng", m.get("che"))) if c_]
            d = [f"{mid} — {m.get('ten')} (nhóm {m.get('nhom')}{', ' + ', '.join(nhan) if nhan else ''})", str(m.get("mo_ta") or "")]
            for k, v in (m.get("tham_so") or {}).items():
                d.append(f"  {k}: {v}")
            if m.get("bat_buoc") or m.get("tham_so_bat_buoc"):
                d.append("BẮT BUỘC (thiếu → thieu_truong): " + ", ".join(str(x) for x in (m.get("bat_buoc") or m.get("tham_so_bat_buoc"))))
            if m.get("bat_buoc_khi"):
                d.append("BẮT BUỘC khi có điều kiện (xem mô tả từng tham số): " + ", ".join(str(x) for x in m["bat_buoc_khi"]))
            md = [k for k in (m.get("mac_dinh") or {})]
            if md:
                d.append("tham số mẫu tự điền khi bỏ trống (ghi vào tham_so để chọn khác): " + ", ".join(md))
            d.append("tham số khác bỏ trống: theo mô tả từng tham số (\"bỏ trống = …\" hoặc quyết định kênh).")
            if not m.get("toan_khung"):
                d.append("vi_tri: PHẢI ghi x,y (so_voi khung; thiếu → thieu_truong); anchor bỏ = neo của mẫu; w,h bỏ = quyết định vi_tri.hop_mac_dinh.mau")
            d.append("hộp của mẫu: " + json.dumps(m.get("hop") or {}, ensure_ascii=False))
            if m.get("vi_du"):
                d.append("cú pháp tham_so (chỉ dạng, điền giá trị của bạn): " + json.dumps(_cu_phap(m.get("vi_du")), ensure_ascii=False))
            return "\n".join(d)
    return f"không có mẫu {mid}"


TOI_DA_WEB = 2200


def _web(toi_da=TOI_DA_WEB):
    """hợp đồng lớp web (dung.web.tu_dien_web) — cắt ở ranh dòng để tổng từ điển ≤ TOI_DA (bản đầy đủ: `python v3/dung/web.py --tu-dien`)"""
    try:
        from dung import web as _W
        f = getattr(_W, "tu_dien_web", None)
        s = ("## " + f().strip()) if f else ""
    except Exception:
        return ""
    if len(s) <= toi_da:
        return s
    giu, n = [], 0
    for d in s.splitlines():
        if n + len(d) + 1 > toi_da - 80:
            break
        giu.append(d); n += len(d) + 1
    return "\n".join(giu) + "\n… (hợp đồng lớp web đầy đủ: dung.web.tu_dien_web() trong v3/)"


def tu_dien(khung=(1080, 1920)):
    W, H = (int(khung[0]), int(khung[1])) if khung else (1080, 1920)
    co_dinh = _co_dinh(W, H)
    kho = KHO_VIDEO.replace("{PY}", python_studio())
    web = _web()
    con = TOI_DA - len(co_dinh) - len(kho) - len(web) - 6
    dm = ""
    for bac in range(5):
        dm = danh_muc_mau(bac)
        if len(dm) <= con:
            break
    if len(dm) > con:                                   # vẫn thừa: cắt theo dòng, báo số mẫu bị bỏ
        dong = dm.splitlines(); giu = []; n = 0
        for d in dong:
            if n + len(d) + 1 > con - 300:                # chừa chỗ cho dòng báo phần bị cắt (có đường Python)
                break
            giu.append(d); n += len(d) + 1
        con_lai = dong[len(giu):]
        bo = sum(1 for d in con_lai if d.startswith("- "))
        bo += sum(len(d.split(": ", 1)[1].split(" · ")) for d in con_lai if d.startswith("### ") and ": " in d)   # bậc 4: id liền dòng nhóm
        nh = [d[4:].split(":")[0] for d in con_lai if d.startswith("### ")]
        dm = "\n".join(giu) + (f"\n… (+{bo} mẫu bị cắt vì giới hạn từ điển" + (f" — nhóm: {', '.join(nh)}" if nh else "")
                               + f"; xem đủ: `\"{python_studio()}\" v3/ai/tu_dien.py --mau <id>`)" if bo else "")
    return "\n\n".join(x for x in (co_dinh, kho, dm, web) if x)


def _muc(s, ten):
    """nội dung một mục `## <ten>…` của cheat_sheet (tới mục `## ` kế tiếp)"""
    ra, lay = [], False
    for d in s.splitlines():
        if d.startswith("## "):
            if lay:
                break
            lay = d[3:].strip().lower().startswith(ten.lower())
            if not lay:
                continue
        if lay:
            ra.append(d)
    return "\n".join(ra).strip()


def tu_dien_gon(khung=(1080, 1920), phan=("Lớp", "anim", "am"), toi_da=TOI_DA_GON):
    """lượt 2 (tiếp phiên lượt 1): chỉ các mục cheat_sheet được chọn + 1 dòng nhắc thieu_truong/tra_kho, ≤ toi_da ký tự (cắt ở ranh dòng)"""
    W, H = (int(khung[0]), int(khung[1])) if khung else (1080, 1920)
    s = _co_dinh(W, H)
    dau = (f"(khung {W}×{H}; mọi trường bỏ trống → quyết định kênh; thiếu → thieu_truong có `duong`: ghi trường đó vào công thức, hoặc thêm khoá "
           "vào quyet-dinh-kenh.json nếu muốn làm mặc định kênh; tra_kho[].ung_vien = top-5 kèm số đo, đổi bằng cách ghi id kho vào trường đó)")
    ds = [dau] + [m for m in (_muc(s, p) for p in phan) if m]
    ra = "\n".join(ds)
    if len(ra) > toi_da:
        dong = ra.splitlines(); giu = []; n = 0
        for d in dong:
            if n + len(d) + 1 > toi_da - 20:
                break
            giu.append(d); n += len(d) + 1
        ra = "\n".join(giu) + "\n…"
    return ra


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) > 1 and a[0] == "--mau":
        print(chi_tiet_mau(a[1]))
        sys.exit(0)
    gon = False
    if a and a[0] == "--gon":
        gon = True; a = a[1:]
    k = (int(a[0]), int(a[1])) if len(a) > 1 else (1080, 1920)
    s = tu_dien_gon(k) if gon else tu_dien(k)
    print(s)
    print(f"[{len(s)} ký tự]", file=sys.stderr)
