# -*- coding: utf-8 -*-
"""Kho hiệu ứng = DANH MỤC KHẢ NĂNG của engine (KIEN-TRUC §4) — video xem trước 540×960, 3 s cho từng khả năng.

1.2.23 (K-13, K-14 — quyết định của anh 14/11: gỡ gu của người bán khỏi 10 mẫu hiệu ứng):
  - Mỗi mục chỉ còn KHẢ NĂNG (loại lớp, kiểu vào/ra, tách, chuyển cảnh…) + danh sách THAM SỐ kênh/AI quyết (mô tả kiểu + miền giá trị),
    KHÔNG có giá trị thẩm mỹ (màu, font, cỡ, đậm, nhịp, toạ độ) và không có chữ mẫu mang thương hiệu.
  - Xem trước dựng bằng ENGINE THẬT (dung.lop, đúng đối tượng Ctx như dung.tao_ctx) với QUYẾT ĐỊNH CỦA KÊNH (quyet-dinh.json của hồ sơ
    vừa dùng gần nhất, hoặc ho_so truyền vào) — kênh quyết hình dạng, máy chỉ dựng. Thiếu quyết định / font kênh chưa có trong kho /
    engine lỗi → ảnh trung tính + `ghi_chu` ghi rõ lý do (cach "placeholder"). Bỏ hẳn bộ vẽ tay dự phòng (_Ve) và danh sách font ưu tiên.
  - Chép spec (<id>.json) = khung cấu trúc + `tham_so` (khoá → miền) + ghi chú "trường bỏ trống lấy từ quyết định kênh".

sinh(ep=False, tien_do=None, ho_so=None) → [{"id","ten","mo_ta","video","json","anh","cach":"engine|placeholder","kenh","ghi_chu","thieu"}]
   → kho-chi-muc/hieu-ung/<id>.mp4 + <id>.json + <id>.jpg (khung bìa) | <id>.png (ảnh trung tính khi chưa dựng được) + danh-sach.json
danh_sach() → đọc danh-sach.json; danh mục / engine / quyết định kênh đã đổi → [] (api sinh lại ở nền)
duong_file(id, kieu) → đường tệp | None"""
import os, sys, re, json, time, glob, subprocess, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung

W, H, FPS, DAI = 540, 960, 30, 3.0          # khổ video xem trước (ra)
W_TK, H_TK = 1080, 1920                     # khung THIẾT KẾ — số px trong quyết định kênh tính trên khung này (như dung.tao_ctx)
T0_XEM, T1_XEM = 0.3, DAI - 0.2             # lớp hiện trong khoảng này của clip xem trước (chỉ để XEM, không chép vào spec)
NEN_XEM = (34, 34, 38)                      # khung xem trước TRUNG TÍNH (xám) — không phải màu của video, không chép vào spec
LUOI_XEM = (255, 255, 255, 16)
PHIEN_DANH_MUC = 3                          # đổi danh mục → danh-sach.json cũ hết hạn
CHU_XEM = "Chữ xem trước"                   # chữ trung tính để thấy chuyển động (không mang thương hiệu, không chép vào spec)
GHI_CHU_SPEC = ("Khung cấu trúc của khả năng — KHÔNG có giá trị thẩm mỹ. Trường bỏ trống engine lấy từ QUYẾT ĐỊNH KÊNH (quyet-dinh.json); "
                "kênh chưa quyết thì công thức báo thieu_truong để AI ghi. `tham_so` liệt kê các khoá AI/kênh có thể đặt kèm miền giá trị.")


def _hd():
    from ai import hop_dong
    return hop_dong


# ============================================================================= danh mục KHẢ NĂNG (không giá trị)
def _ts_chu(goc=""):
    """tham số kiểu dáng chữ — mô tả kiểu + miền, không có giá trị mẫu"""
    hd = _hd()
    p = goc
    return {
        f"{p}kieu_dang.font": "vai font (tieu_de | phu_de | nhan — theo font của quyết định kênh) hoặc id kho font / họ font",
        f"{p}kieu_dang.co": "cỡ chữ: px trên khung thiết kế (số > 0)",
        f"{p}kieu_dang.dam": "độ đậm 100–900",
        f"{p}kieu_dang.mau": "màu chữ #RRGGBB hoặc #RRGGBBAA",
        f"{p}kieu_dang.gradient": "{mau: [#…, #…], goc: độ 0–360} hoặc null",
        f"{p}kieu_dang.vien": "[{w: px ≥ 0, mau: #…}] hoặc null",
        f"{p}kieu_dang.bong": "[{x: px, y: px, mo: px ≥ 0, mau: #…}] hoặc null",
        f"{p}kieu_dang.nen": "{mau: #…, dem: [ngang, dọc] px, bo: px} hoặc null",
        f"{p}kieu_dang.hoa": "true | false (viết hoa)",
        f"{p}kieu_dang.can": " | ".join(hd.CAN),
        f"{p}kieu_dang.rong_max": "bề rộng xếp dòng: tỉ lệ khung (0–1] hoặc px",
    }


def _ts_vi_tri():
    hd = _hd()
    return {"vi_tri.anchor": " | ".join(hd.ANCHOR), "vi_tri.x / vi_tri.y": "toạ độ 0–1 so với `so_voi`",
            "vi_tri.so_voi": " | ".join(hd.SO_VOI), "vi_tri.w / vi_tri.h": "(tuỳ chọn) tỉ lệ khung 0–1 hoặc px"}


def _ts_anim():
    hd = _hd()
    return {"anim.vao.kieu / anim.ra.kieu": " | ".join(hd.ANIM_KIEU), "anim.vao.dai / anim.ra.dai": "giây ≥ 0",
            "anim.vao.ease / anim.ra.ease": " | ".join(hd.EASE),
            "anim.vao.tu / anim.ra.toi": "trạng thái đầu/cuối {scale, opacity 0–1, x px, y px, rot độ, blur px}",
            "anim.tach": " | ".join(hd.TACH), "anim.so_le": "giây giữa hai phần khi tách (≥ 0)"}


def _noi(*ds):
    r = {}
    for d in ds:
        r.update(d)
    return r


def _kha_nang():
    """→ [mục]: id, ten, mo_ta, khung (cấu trúc để chép — không giá trị), tham_so (khoá → miền), xem (cách dựng xem trước)"""
    hd = _hd()
    ds = []
    noi_chu = {"text": "<lời của video>"}
    tg = {"t0": "<giây thành phẩm>", "t1": "<giây thành phẩm>"}
    for k in [x for x in hd.ANIM_KIEU if x != "none"]:
        ds.append({"id": f"chu_vao_{k}", "ten": f"Chữ — kiểu vào `{k}`",
                   "mo_ta": f"Lớp chữ hiện bằng kiểu vào `{k}` của engine. Cỡ, màu, font, độ dài, ease, trạng thái đầu do kênh/AI quyết.",
                   "khung": {"lop": dict({"id": "<id>", "kieu": "chu", "noi_dung": noi_chu, "anim": {"vao": {"kieu": k}}}, **tg)},
                   "tham_so": _noi(_ts_chu(), _ts_vi_tri(), _ts_anim()),
                   "xem": {"lop": [{"id": "chu", "kieu": "chu", "noi_dung": {"text": CHU_XEM}, "anim": {"vao": {"kieu": k}}}]}})
    for t in [x for x in hd.TACH if x in ("tu", "ky_tu")]:
        ds.append({"id": f"chu_tach_{t}", "ten": "Chữ tách " + ("từng từ" if t == "tu" else "từng ký tự"),
                   "mo_ta": f"Lớp chữ chia phần (`anim.tach: {t}`), mỗi phần vào lệch nhau `anim.so_le` giây theo kiểu vào của kênh.",
                   "khung": {"lop": dict({"id": "<id>", "kieu": "chu", "noi_dung": noi_chu, "anim": {"tach": t}}, **tg)},
                   "tham_so": _noi(_ts_chu(), _ts_vi_tri(), _ts_anim()),
                   "xem": {"lop": [{"id": "chu", "kieu": "chu", "noi_dung": {"text": CHU_XEM}, "anim": {"tach": t}}]}})
    ds.append({"id": "the", "ten": "Thẻ (chữ trong hình nền)",
               "mo_ta": "Lớp `the`: chữ (± icon) nằm trong hình nền pill/chữ nhật. Hình, màu, bo, đệm, bóng, chữ do kênh/AI quyết.",
               "khung": {"lop": dict({"id": "<id>", "kieu": "the", "noi_dung": {"text": "<chữ thẻ>", "icon": "<id kho icon | null>"}}, **tg)},
               "tham_so": _noi({"kieu_dang.hinh": "pill | rect", "kieu_dang.mau": "màu nền #…", "kieu_dang.bo": "px ≥ 0",
                                "kieu_dang.dem": "[ngang, dọc] px", "kieu_dang.vien": "{w: px, mau: #…} hoặc null",
                                "kieu_dang.bong": "[{x, y, mo, mau}] hoặc null"}, _ts_chu("kieu_dang.chu."), _ts_vi_tri(), _ts_anim()),
               "xem": {"lop": [{"id": "the", "kieu": "the", "noi_dung": {"text": CHU_XEM}}]}})
    for loai, ten, mo in (("gach_chan", "Đường gạch chân vẽ dần", "Lớp `duong` loại gạch chân: nét vẽ dần từ điểm `tu` tới `den`."),
                          ("khung", "Khung vẽ dần", "Lớp `duong` loại khung: viền hình chữ nhật vẽ dần quanh vùng `tu`–`den`.")):
        xem = {"loai": loai, "tu": [0.2, 0.6], "den": [0.8, 0.6]} if loai == "gach_chan" else {"loai": loai, "tu": [0.15, 0.4], "den": [0.85, 0.6]}
        ds.append({"id": f"duong_{loai}", "ten": ten, "mo_ta": mo + " Dày nét, giây vẽ, ease, màu do kênh/AI quyết.",
                   "khung": {"lop": dict({"id": "<id>", "kieu": "duong", "noi_dung": {"loai": loai, "tu": "[x, y] 0–1", "den": "[x, y] 0–1"}}, **tg)},
                   "tham_so": {"kieu_dang.w": "dày nét px > 0", "kieu_dang.ve": "giây vẽ ≥ 0", "kieu_dang.ease": " | ".join(hd.EASE),
                               "kieu_dang.mau": "màu #…", "kieu_dang.bo": "(khung) bo góc px ≥ 0"},
                   "xem": {"lop": ([{"id": "chu", "kieu": "chu", "noi_dung": {"text": CHU_XEM}}] if loai == "gach_chan" else [])
                           + [{"id": "duong", "kieu": "duong", "noi_dung": xem}]}})
    ds.append({"id": "hinh", "ten": "Ảnh / hình minh hoạ",
               "mo_ta": "Lớp `hinh` từ id kho hoặc đường dẫn: fit, bo góc, viền, bóng; `anim.ken_burns.z` [đầu, cuối] để phóng chậm (AI ghi).",
               "khung": {"lop": dict({"id": "<id>", "kieu": "hinh", "noi_dung": {"duong": "<id kho | đường dẫn>"}}, **tg)},
               "tham_so": _noi({"kieu_dang.fit": "cover | contain", "kieu_dang.bo": "px ≥ 0", "kieu_dang.vien": "{w, mau} hoặc null",
                                "kieu_dang.bong": "[{x, y, mo, mau}] hoặc null", "anim.ken_burns.z": "[đầu, cuối] ≥ 1",
                                "anim.ken_burns.ease": " | ".join(hd.EASE)}, _ts_vi_tri(), _ts_anim()),
               "xem": {"lop": [{"id": "hinh", "kieu": "hinh", "noi_dung": {"duong": "<anh_mau>"}, "vi_tri": {"w": 0.8, "h": 0.45}}]}})
    ds.append({"id": "phu_de_karaoke", "ten": "Phụ đề karaoke",
               "mo_ta": "Phụ đề theo cụm lời, từ đang nói tô màu nổi (`phu_de.karaoke`). Chế độ, số chữ/cụm, kiểu dáng, vị trí, màu nổi do kênh/AI quyết.",
               "khung": {"phu_de": {"karaoke": True}},
               "tham_so": _noi({"phu_de.che_do": "cum | tat | …(theo hop_dong)", "phu_de.toi_da_chu": "số ký tự tối đa mỗi cụm > 0",
                                "phu_de.mau_noi": "màu từ đang nói #…", "phu_de.hien": "noi | dan", "phu_de.keo_dai": "giây ≥ 0",
                                "phu_de.lang_ngat": "giây lặng để ngắt cụm ≥ 0", "phu_de.tween": "giây ≥ 0"},
                               _ts_chu("phu_de."), {"phu_de.vi_tri": "như vi_tri", "phu_de.anim": "như anim"}),
               "xem": {"phu_de": {"karaoke": True}, "tu": "Phụ đề xem trước theo từng từ nói"}})
    ds.append({"id": "chuyen_canh_flash", "ten": "Chuyển cảnh flash",
               "mo_ta": "Chớp sáng tại mốc cắt (`chuyen_canh[].kieu: flash`). Độ dài và tỉ lệ sáng lên/tắt dần do kênh/AI quyết.",
               "khung": {"chuyen_canh": [{"t": "<giây mốc cắt>", "kieu": "flash"}]},
               "tham_so": {"chuyen_canh[].dai": "giây 0–2 (thiếu → quyết định kênh chuyen_canh.flash_dai)",
                           "chuyen_canh[].len": "tỉ lệ phần sáng lên 0,05–0,95 (thiếu → chuyen_canh.flash_len)"},
               "xem": {"chuyen_canh": "flash"}})
    ds.append({"id": "chuyen_canh_zoom", "ten": "Chuyển cảnh zoom",
               "mo_ta": "Phóng dần tới mốc cắt rồi thu về (`chuyen_canh[].kieu: zoom`), dựng bằng camera của engine. Độ phóng, độ dài do kênh/AI quyết.",
               "khung": {"chuyen_canh": [{"t": "<giây mốc cắt>", "kieu": "zoom"}]},
               "tham_so": {"chuyen_canh[].dai": "giây 0–2 (thiếu → chuyen_canh.zoom_dai)", "chuyen_canh[].z": "độ phóng 1,01–2 (thiếu → chuyen_canh.zoom_z)"},
               "xem": {"chuyen_canh": "zoom"}})
    return ds


def danh_sach_mau():
    """danh mục khả năng (giữ tên hàm cũ cho người gọi/kiểm thử)"""
    return _kha_nang()


# ============================================================================= quyết định kênh dùng để xem trước
def _thu_muc_ho_so():
    return chung.duong("ho_so")


def quyet_dinh_xem(ho_so=None):
    """→ (qd | None, tên hồ sơ | None, đường tệp | None). ho_so=None → hồ sơ có quyet-dinh.json sửa gần nhất (kênh vừa dùng). CHỈ ĐỌC."""
    goc = _thu_muc_ho_so()
    if ho_so:
        ung = [os.path.join(goc, str(ho_so), "quyet-dinh.json")]
    else:
        ung = sorted(glob.glob(os.path.join(goc, "*", "quyet-dinh.json")), key=lambda p: -os.path.getmtime(p))
    for p in ung:
        qd = chung.doc_json(p)
        if isinstance(qd, dict) and qd:
            return qd, os.path.basename(os.path.dirname(p)), p
    return None, None, None


def _khoa_phien(qd_p):
    """khoá hạn của danh-sach.json: danh mục + mã engine (mtime dung/*.py, tệp này) + tệp quyết định kênh (đường, mtime, cỡ)"""
    g = os.path.dirname(os.path.abspath(__file__))
    tep = [os.path.abspath(__file__)] + sorted(glob.glob(os.path.join(os.path.dirname(g), "dung", "*.py")))
    m = [round(os.path.getmtime(p), 3) for p in tep if os.path.isfile(p)]
    q = None
    if qd_p and os.path.isfile(qd_p):
        st = os.stat(qd_p)
        q = [os.path.basename(os.path.dirname(qd_p)), round(st.st_mtime, 3), st.st_size]
    return chung.bam({"phien": PHIEN_DANH_MUC, "m": m, "q": q, "khung": [W, H, FPS, DAI, W_TK, H_TK]})


def _thu_muc():
    d = os.path.join(chung.duong("kho_chi_muc"), "hieu-ung")
    os.makedirs(d, exist_ok=True)
    return d


# ============================================================================= engine thật
class _Kho:
    def lay(self, id_):
        try:
            from kho import tim
            return tim.lay(id_)
        except Exception:
            return None


def _giai_font(ten, qd):
    """vai | id kho | họ font | đường dẫn → tệp font CÓ trong kho máy này, hoặc None (không mượn font khác — xem trước phải đúng font kênh)"""
    if isinstance(ten, str) and os.path.isfile(ten):
        return ten
    gia = ((qd or {}).get("font") or {}).get(ten, ten) if isinstance(ten, str) else None
    if not isinstance(gia, str) or not gia.strip():
        return None
    if os.path.isfile(gia):
        return gia
    try:
        from kho import tim
        m = tim.lay(gia)
        if m and m.get("duong") and os.path.isfile(m["duong"]):
            return m["duong"]
        can = chung.khong_dau(gia).lower().strip()
        dam = ((qd or {}).get("chu") or {}).get("dam")
        ung = [x for x in tim.tat_ca() if x.get("loai") == "font" and x.get("duong") and os.path.isfile(x["duong"])
               and chung.khong_dau(str((x.get("so_do") or {}).get("ho") or x.get("ten") or "")).lower().strip() == can]
        if not ung:
            return None
        ung.sort(key=lambda x: (bool((x.get("so_do") or {}).get("nghieng")), not x.get("du_dau"),
                                abs(float((x.get("so_do") or {}).get("dam") or 400) - float(dam if isinstance(dam, (int, float)) else 400))))
        return ung[0]["duong"]
    except Exception:
        return None


def tao_ctx(qd):
    """Ctx của engine (dung.lop.Ctx — đối tượng có .W .H .fps .quyet_dinh, như dung.tao_ctx) cho khung thiết kế xem trước.
    Font chỉ lấy trong kho; không có → ThieuTruong rõ ràng (không lặng lẽ dùng font mặc định của máy)."""
    from dung import lop as L

    class CtxXem(L.Ctx):
        def font_file(self, ten):
            p = _giai_font(ten, qd)
            if p:
                return p
            gia = ((qd or {}).get("font") or {}).get(ten, ten) if isinstance(ten, str) else ten
            raise L.ThieuTruong(f"font.{ten}", f"font `{gia}` của kênh chưa có trong kho máy này (thêm font vào kho rồi bấm dựng lại)")
    ctx = CtxXem(W_TK, H_TK, FPS, kho=_Kho(), quyet_dinh=qd if isinstance(qd, dict) else None)
    ctx.pc = {}
    return ctx


def _mat_ve(sk):
    """mặt vẽ RGBA 8 bit (đúng -pix_fmt rgba của ffmpeg; mặc định N32 của Windows là BGRA)"""
    return sk.Surface.MakeRaster(sk.ImageInfo.Make(W_TK, H_TK, sk.kRGBA_8888_ColorType, sk.kPremul_AlphaType))


def _nen(c, sk):
    """khung xem trước trung tính: xám phẳng + lưới mảnh (thấy vị trí/chuyển động) — không phải nền video"""
    c.clear(sk.Color(*NEN_XEM))
    p = sk.Paint(Color=sk.Color(*LUOI_XEM), StrokeWidth=2, Style=sk.Paint.kStroke_Style)
    b = W_TK // 12
    for x in range(0, W_TK + 1, b):
        c.drawLine(x, 0, x, H_TK, p)
    for y in range(0, H_TK + 1, b):
        c.drawLine(0, y, W_TK, y, p)


def _spec_xem(s):
    s = json.loads(json.dumps(s))
    s.setdefault("t0", T0_XEM); s.setdefault("t1", T1_XEM)
    nd = s.get("noi_dung") or {}
    if nd.get("duong") == "<anh_mau>":
        from kho import xem_truoc
        nd["duong"] = xem_truoc.mau_anh()
    return s


def _lop_xem(hu, ctx):
    """→ [(lớp engine, t0)]"""
    from dung import lop as L
    x = hu["xem"]
    if "phu_de" in x:
        tus, n = x["tu"].split(), len(x["tu"].split())
        buoc = (T1_XEM - T0_XEM) / n
        loi = {"tu": [{"w": w, "a": round(T0_XEM + i * buoc, 3), "b": round(T0_XEM + (i + 1) * buoc - 0.02, 3)} for i, w in enumerate(tus)]}
        return [(l, l.t0) for l in L.phu_de_sang_lop(loi, [], x["phu_de"], ctx)]
    ra = []
    for s in x.get("lop") or []:
        l = L.tao_lop(_spec_xem(s), ctx)
        ra.append((l, l.t0))
    return ra


def _ghi_mp4(duong, khung_iter, vf, w_vao=None, h_vao=None):
    """khung_iter: bytes RGBA w_vao×h_vao (mặc định khung thiết kế) từng khung → mp4 h264 W×H (CPU, libx264). Ghi tệp tạm rồi os.replace."""
    w_vao, h_vao = w_vao or W_TK, h_vao or H_TK
    tmp = duong + f".{os.getpid()}.tmp.mp4"
    cmd = [chung.duong("ffmpeg"), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w_vao}x{h_vao}", "-r", str(FPS), "-i", "-",
           "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-movflags", "+faststart", tmp]
    e = dict(os.environ); e.setdefault("PYTHONUTF8", "1")
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env=e, creationflags=chung._NO_WINDOW)
    err = ""
    try:
        try:
            for b in khung_iter:
                pr.stdin.write(b)
        finally:
            try:
                pr.stdin.close()
            except OSError:
                pass
            err = pr.stderr.read().decode("utf-8", "replace")
            pr.wait(timeout=300)
        if pr.returncode != 0:
            raise RuntimeError("ffmpeg: " + err[-200:])
        os.replace(tmp, duong)
    except BaseException:
        if pr.poll() is None:
            pr.kill()
        raise
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _luu_jpg(skia, img, jpg):
    """T4-15: ảnh bìa ghi tệp tạm (tên riêng theo tiến trình) rồi os.replace — tắt máy giữa lúc ghi không để lại jpg dở được coi là xong"""
    tmp = jpg + f".{os.getpid()}.tmp.jpg"
    try:
        img.save(tmp, skia.kJPEG)
        os.replace(tmp, jpg)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _dung_lop(hu, ctx, mp4, jpg):
    import skia
    lops = _lop_xem(hu, ctx)
    surf = _mat_ve(skia)
    c = surf.getCanvas()
    n = int(round(DAI * FPS)); bia = int(1.2 * FPS)

    def khung():
        for i in range(n):
            t = i / FPS
            _nen(c, skia)
            for l, t0 in lops:
                if not (l.t0 <= t < l.t1):
                    continue
                x0, y0 = l.hop()[:2]
                c.drawImage(l.ve(t - l.t0, tra_skia=True), x0, y0)
            img = surf.makeImageSnapshot()
            if i == bia:
                _luu_jpg(skia, img.resize(W, H), jpg)
            yield img.tobytes()
    _ghi_mp4(mp4, khung(), f"scale={W}:{H}:flags=bicubic")


def _dung_chuyen_canh(hu, qd, mp4, jpg):
    """chuyển cảnh dựng bằng đúng bộ lọc của engine: flash = ghep._flash_filters; zoom = cong_thuc._zoom_chuyen_canh → camera.bieu_thuc_crop.
    Số (dai, len, z, ease) lấy từ quyết định kênh; thiếu → ThieuTruong."""
    import skia
    from dung import lop as L, camera as CAM
    kieu = hu["xem"]["chuyen_canh"]
    ctx_q = types.SimpleNamespace(quyet_dinh=qd if isinstance(qd, dict) else None)
    t_cat = DAI / 2
    if kieu == "flash":
        from dung import ghep
        dai, len_ = float(L.quyet(ctx_q, "chuyen_canh.flash_dai")), float(L.quyet(ctx_q, "chuyen_canh.flash_len"))
        loc, _ = ghep._flash_filters({"chuyen_canh": [{"t": t_cat, "kieu": "flash", "dai": dai, "len": len_}]}, DAI)
        vf = ",".join([f"scale={W}:{H}:flags=bicubic"] + loc)
    else:
        from ai import cong_thuc
        dai, z = float(L.quyet(ctx_q, "chuyen_canh.zoom_dai")), float(L.quyet(ctx_q, "chuyen_canh.zoom_z"))
        kfs = cong_thuc._zoom_chuyen_canh([], [{"t": t_cat, "kieu": "zoom", "dai": dai, "z": z}])
        vf = CAM.bieu_thuc_crop(kfs, W, H, FPS, ease_mac_dinh=L.quyet(ctx_q, "camera.ease", None))
    surf = _mat_ve(skia)
    c = surf.getCanvas()
    vien = skia.Paint(AntiAlias=True, Color=skia.Color(200, 200, 205), StrokeWidth=10, Style=skia.Paint.kStroke_Style)
    n = int(round(DAI * FPS)); bia = int(t_cat * FPS)

    def khung():
        for i in range(n):
            t = i / FPS
            _nen(c, skia)
            if t < t_cat:                               # cảnh 1 / cảnh 2 = hai hình học trung tính (tròn / vuông)
                c.drawCircle(W_TK / 2, H_TK / 2, W_TK * 0.3, vien)
            else:
                c.drawRect(skia.Rect.MakeXYWH(W_TK * 0.2, H_TK / 2 - W_TK * 0.3, W_TK * 0.6, W_TK * 0.6), vien)
            img = surf.makeImageSnapshot()
            if i == bia:
                _luu_jpg(skia, img.resize(W, H), jpg)
            yield img.tobytes()
    _ghi_mp4(mp4, khung(), vf)


def _placeholder(duong_png):
    """ảnh trung tính (không chữ, không font, không màu nhấn) — lý do nằm trong ghi_chu, giao diện kho hiện bằng chữ"""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (W, H), NEN_XEM)
    dr = ImageDraw.Draw(im)
    dr.rectangle([W * 0.15, H * 0.35, W * 0.85, H * 0.65], outline=(90, 90, 96), width=3)
    dr.line([W * 0.15, H * 0.35, W * 0.85, H * 0.65], fill=(90, 90, 96), width=3)
    dr.line([W * 0.15, H * 0.65, W * 0.85, H * 0.35], fill=(90, 90, 96), width=3)
    tmp = duong_png + ".tmp.png"
    im.save(tmp)
    os.replace(tmp, duong_png)
    return duong_png


def _ly_do(ex):
    """câu lý do tiếng Việt cho người dùng + danh sách trường thiếu"""
    duong = getattr(ex, "duong", None)
    if duong:
        goi_y = getattr(ex, "goi_y", "") or ""
        return (f"Kênh chưa quyết `{duong}`" + (f" — {goi_y}" if goi_y else "") +
                " — xem trước dựng theo quyết định kênh (quyet-dinh.json); AI ghi trường này khi dựng video của kênh."), [duong]
    return f"Engine chưa dựng được: {type(ex).__name__}: {str(ex)[:200]}", []


def _sinh_mot(hu, d, qd, ten_kenh):
    hid = hu["id"]
    mp4, js, jpg, png = (os.path.join(d, hid + x) for x in (".mp4", ".json", ".jpg", ".png"))
    chung.ghi_json(js, {"kha_nang": hu["ten"], "mo_ta": hu["mo_ta"], **hu["khung"], "tham_so": hu["tham_so"], "ghi_chu": GHI_CHU_SPEC})
    ra = {"id": hid, "ten": hu["ten"], "mo_ta": hu["mo_ta"], "json": os.path.basename(js), "video": "", "anh": "", "cach": "",
          "kenh": ten_kenh}
    try:
        if "chuyen_canh" in hu["xem"]:
            _dung_chuyen_canh(hu, qd, mp4, jpg)
        else:
            _dung_lop(hu, tao_ctx(qd), mp4, jpg)
        ra.update({"video": os.path.basename(mp4), "anh": os.path.basename(jpg), "cach": "engine",
                   "ghi_chu": f"Dựng bằng engine theo quyết định kênh `{ten_kenh}`." if ten_kenh else "Dựng bằng engine."})
        for p in (png,):
            if os.path.isfile(p):
                os.remove(p)
        return ra
    except Exception as ex:
        cau, thieu = _ly_do(ex)
        if not qd:
            cau = "Chưa có quyết định kênh nào trên máy — " + cau
        chung.log(None, f"(kho hiệu ứng {hid}: {cau})")
        _placeholder(png)
        for p in (mp4, jpg):
            try:
                if os.path.isfile(p):
                    os.remove(p)
            except OSError:
                pass
        ra.update({"anh": os.path.basename(png), "cach": "placeholder", "ghi_chu": cau, "thieu": thieu})
        return ra


def sinh(ep=False, tien_do=None, ho_so=None):
    """dựng xem trước MỌI khả năng bằng engine theo quyết định kênh → danh sách (ghi danh-sach.json). ep giữ cho tương thích: luôn dựng lại
    khi gọi (danh_sach() đã trả bản cũ nếu còn hạn). ho_so=None → kênh có quyết định sửa gần nhất."""
    d = _thu_muc()
    ds = danh_sach_mau()
    qd, ten, qd_p = quyet_dinh_xem(ho_so)
    khoa = _khoa_phien(qd_p)
    ra = []
    for i, hu in enumerate(ds):
        if tien_do:
            tien_do(i, len(ds), hu["ten"])
        ra.append(_sinh_mot(hu, d, qd, ten))
    chung.ghi_json(os.path.join(d, "danh-sach.json"), {"khoa": khoa, "kenh": ten, "luc": time.strftime("%Y-%m-%d %H:%M:%S"), "muc": ra})
    ids = {h["id"] for h in ds}
    for p in glob.glob(os.path.join(d, "*")):                 # tệp của mẫu cũ (10 mẫu gu người bán) không còn trong danh mục → xoá
        b = os.path.basename(p)
        if b == "danh-sach.json":
            continue
        if ".tmp." in b or b.endswith(".tmp"):
            # T4-15: tệp tạm (<id>.mp4.<pid>.tmp.mp4) — có thể là của lượt sinh khác đang ghi (tiến trình khác) → chỉ dọn tệp mồ côi > 10 phút
            # (trước: tên tạm không khớp id nên bị xoá ngay giữa lúc tiến trình khác đang ghi)
            try:
                if time.time() - os.path.getmtime(p) < 600:
                    continue
            except OSError:
                continue
        elif os.path.splitext(b)[0] in ids:
            continue
        try:
            os.remove(p)
        except OSError:
            pass
    if tien_do:
        tien_do(len(ds), len(ds), "xong")
    return ra


def danh_sach():
    """danh sách đã dựng; danh mục cũ (bản 1.2.22: list trần), engine đổi hoặc quyết định kênh đổi → [] để api dựng lại ở nền"""
    j = chung.doc_json(os.path.join(_thu_muc(), "danh-sach.json"), None)
    if not isinstance(j, dict) or not isinstance(j.get("muc"), list):
        return []
    _, _, qd_p = quyet_dinh_xem()
    if j.get("khoa") != _khoa_phien(qd_p):
        return []
    return j["muc"]


def duong_file(hid, kieu="mp4"):
    """đường dẫn tuyệt đối file của hiệu ứng (mp4|json|jpg|png) hoặc None"""
    hid = re.sub(r"[^a-z0-9_\-]", "", hid or "")
    p = os.path.join(_thu_muc(), f"{hid}.{kieu}")
    return p if os.path.isfile(p) else None


if __name__ == "__main__":
    t = time.time()
    hs = sys.argv[sys.argv.index("--ho-so") + 1] if "--ho-so" in sys.argv else None
    for h in sinh(tien_do=lambda i, n, ten: print(f"  {i}/{n} {ten}", flush=True), ho_so=hs):
        print(h["id"], h["cach"], h.get("video"), h.get("ghi_chu", ""))
    print("giây:", round(time.time() - t, 1))
