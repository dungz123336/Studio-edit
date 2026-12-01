# -*- coding: utf-8 -*-
"""GẮN NGHĨA KHO bằng AI — một lần, có cache, chạy lại chỉ làm mục mới/đổi.

Vì sao: tên file kho là tiếng Anh/viết tắt ("RH-SWOOSH2", "img029") nên tra theo nghĩa tiếng Việt trượt, AI đạo diễn
không "thấy" kho và chỉ dùng vài món. Bước này cho Claude NHÌN (bảng ảnh) hoặc ĐỌC (danh sách âm thanh + số đo) để gắn:
  mo_ta (tiếng Việt ngắn) · tu_khoa [5–12, Việt + Anh] · cam_xuc [] · cong_dung [] · phong_cach [] · mau_chu_dao ·
  nang_luong 1–5 · hop_khung doc|ngang|ca_hai  (font thêm hop_vai [tieu_de|nhan|phu_de] · de_doc 1–5)

Cách gọi AI: Claude Code CLI không tương tác (đã đăng nhập sẵn):
  claude -p "<lệnh>" --output-format json --allowedTools "Read,Write" --add-dir <thư mục bảng> --model <m> ...
  (dữ liệu dài đi qua stdin; mô hình Read ảnh bảng; trả JSON trong `result`; chi phí đọc từ `total_cost_usd`).

Nhóm việc (ưu tiên theo thứ tự): icon → nen (ảnh/video nền, lớp phủ ánh sáng) → font → sfx (gói kèm + "Trending" + phổ biến
trước) → lut → nhac → video.  Hình: bảng 5×6 có số thứ tự + tên tệp (font 3×8 vì ảnh mẫu dài). Âm thanh: lô 150 dòng
(thư mục + tên + dài/LUFS/BPM/đỉnh + đo thêm rẻ trên 3 s: độ sáng phổ Hz, độ dốc tấn công ms).

Lưu (1.2.21): bảng `ai_nghia` trong kho-chi-muc/kho.sqlite {id: {"dau": size-mtime, "ai": {...}, "do": {...}}} — upsert từng mục
(kho/csdl.py; trước là ai-nghia.json ghi cả tệp) → gắn vào bảng `muc` (trường "ai", số đo âm thêm vào so_do).
Nhật ký chi phí: kho-chi-muc/ai-chi-phi.jsonl (xoay khi > 1 MB → .1). Bảng ảnh: kho-chi-muc/bang-ai/<loai>-<số việc>/ (1.2.23: mỗi việc một
thư mục riêng = cwd của claude) — xoá ngay sau khi gắn nghĩa xong; việc thiếu kết quả giữ thư mục + tho-*.txt để xem vì sao.
Kết quả AI thô chưa ghi được csdl: kho-chi-muc/bang-ai/tho/ (1.2.23, dùng lại lần sau, tự dọn sau 30 ngày).

    python v3/kho/gan_nghia.py --uoc                    # chỉ ước số lượt + chi phí
    python v3/kho/gan_nghia.py --ngan-sach 3            # chạy thật (dừng trước khi vượt ngân sách USD)
    python v3/kho/gan_nghia.py --loai icon,nen --toi-da 2 --song-song 3
"""
import os, sys, re, json, time, math, shutil, threading, subprocess, argparse, errno, hashlib, sqlite3
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung
from kho import lap as _lap

THU_TU = ["icon", "nen", "font", "sfx", "lut", "nhac", "video"]
MODEL_MAC_DINH = {"icon": "sonnet", "nen": "sonnet", "video": "haiku", "font": "haiku", "lut": "haiku", "sfx": "haiku", "nhac": "haiku"}
UOC_USD = {("sonnet", "hinh"): 0.08, ("haiku", "hinh"): 0.03, ("sonnet", "chu"): 0.35, ("haiku", "chu"): 0.14,
           ("opus", "hinh"): 0.15, ("opus", "chu"): 0.5}        # đo thật 23/10 (tắt thinking): sonnet bảng 30 ô ≈ 0,08–0,10 · haiku lô 150 âm ≈ 0,13
LO_AM = 100
LUOI = {"hinh": (5, 6), "font": (3, 8)}
# 1.2.23 (K-11): đã GỠ CONG_DUNG_SFX / CONG_DUNG_NHAC / CONG_DUNG_HINH (danh sách vai dựng cố định theo một lối video ngắn, từng ép
# mô hình 'ưu tiên đúng các nhãn') — cong_dung nay do mô hình tự viết theo tính chất tài nguyên (CD_TU_DO).

_khoa = threading.Lock()
_NO = chung._NO_WINDOW


# ----------------------------------------------------------------------------- đường dẫn
def _dm():
    return chung.duong("kho_chi_muc")


def _p_cache():
    """(giữ cho mã cũ tham chiếu) — cache nay nằm trong bảng ai_nghia của kho.sqlite"""
    return os.path.join(_dm(), "ai-nghia.json")


CHI_PHI_TOI_DA = 1_000_000       # byte: ai-chi-phi.jsonl vượt → xoay sang .1 (giữ 1 bản cũ)


def _p_chi_phi():
    return os.path.join(_dm(), "ai-chi-phi.jsonl")


def _thu_bang():
    d = os.path.join(_dm(), "bang-ai")
    os.makedirs(d, exist_ok=True)
    return d


def _thu_viec(loai, so_viec):
    """T4-10: thư mục làm việc RIÊNG của 1 việc (bang-ai/<loai>-<số>/) — cwd + --add-dir của claude, nơi duy nhất _cuu_tu_file quét.
    Việc song song không còn 'cứu' nhầm tệp JSON của nhau. Dọn sạch lúc bắt đầu (tệp cũ của lần trước không lẫn vào)."""
    d = os.path.join(_thu_bang(), f"{loai}-{int(so_viec):03d}")
    if os.path.isdir(d):
        shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d, exist_ok=True)
    return d


class KhongCoClaude(RuntimeError):
    """không tìm thấy / không chạy được Claude Code CLI — lỗi nghiêm trọng, dừng cả lần gắn nghĩa (T4-09)"""


class KhoDangTat(RuntimeError):
    """T4-11 (vòng 2): tiến trình kho đang tắt (don_con đã chạy) — không bật claude mới, dừng cả lần gắn nghĩa"""


def _claude_exe():
    """đường tới claude.exe thật (tránh .cmd: cmd.exe phá tham số dài/có xuống dòng)"""
    c = (chung.cau_hinh().get("ai") or {}).get("claude") or ""
    if c and os.path.isfile(c):
        return c
    w = shutil.which("claude")
    if not w:
        raise KhongCoClaude("không thấy lệnh claude (Claude Code CLI) trong PATH — cài / đăng nhập Claude Code trong Studio")
    if w.lower().endswith((".cmd", ".bat", ".ps1")) or not os.path.splitext(w)[1]:
        d = os.path.dirname(w)
        exe = os.path.join(d, "node_modules", "@anthropic-ai", "claude-code", "bin", "claude.exe")
        if os.path.isfile(exe):
            return exe
        w2 = shutil.which("claude.exe")
        if w2:
            return w2
    return w


def _lenh_claude():
    """phần đầu dòng lệnh gọi Claude Code ([claude.exe]); phép thử thay bằng [python, claude_giả.py]"""
    return [_claude_exe()]


def _model(loai):
    ai = chung.cau_hinh().get("ai") or {}
    ghi = ai.get("model_gan_nghia") or {}
    if isinstance(ghi, str):
        return ghi
    return ghi.get(loai) or MODEL_MAC_DINH.get(loai, "haiku")


# ----------------------------------------------------------------------------- cache
def doc_cache():
    from kho import csdl
    return csdl.ai_nghia_tat_ca()


GHI_LUI = (1, 2, 4, 8, 15)            # T4-09: giây chờ giữa các lần thử ghi lại khi csdl đang bị khoá (lập chỉ mục ghi giao dịch lớn)


def _ghi_cache(cache, ids=None):
    """1.2.21: upsert vào bảng ai_nghia CHỈ các id vừa đổi (ids); không ghi cả tệp. ids=None → upsert hết (chỉ khi nhập tay).
    1.2.23 (T4-09): 'database is locked' / 'busy' → thử lại có lùi dần (GHI_LUI); vẫn hỏng thì ném lỗi (kết quả thô còn trong bang-ai/tho/)."""
    from kho import csdl
    ds = {k: cache[k] for k in (ids if ids is not None else cache) if k in cache}
    if not ds:
        return 0
    for lan, cho in enumerate(GHI_LUI + (None,)):
        try:
            return csdl.upsert_ai_nghia(ds)
        except sqlite3.OperationalError as e:
            if cho is None or not re.search(r"locked|busy", str(e), re.I):
                raise
            chung.log(None, f"(gắn nghĩa: csdl đang bận ({e}) — thử ghi lại sau {cho} s)")
            time.sleep(cho)


def _nhat_ky_chi_phi(d):
    with _khoa:
        p = _p_chi_phi()
        try:                                     # 1.2.21: xoay 1 MB (append vô hạn → rác)
            if os.path.isfile(p) and os.path.getsize(p) > CHI_PHI_TOI_DA:
                os.replace(p, p + ".1")
        except OSError:
            pass
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")


def tong_chi_phi():
    t = 0.0
    for p in (_p_chi_phi(), _p_chi_phi() + ".1"):
        for d in chung.doc_jsonl(p):
            t += float(d.get("usd") or 0)
    return t


# ----------------------------------------------------------------------------- chọn việc
_PHO_BIEN = ("whoosh", "swoosh", "swish", "pop", "click", "ding", "bell", "riser", "impact", "hit", "transition", "glitch", "typing",
             "notification", "cash", "money", "camera", "shutter", "boom", "bass", "drop", "tick", "clock", "vut", "bup", "chuong",
             "dam", "dang len", "go phim", "subdrop", "trending", "chuyen", "xuat hien")


def _uu_tien(m):
    """khoá sắp: gói kèm trước, rồi 'Trending', rồi tên/thư mục chứa từ phổ biến, rồi ngắn"""
    ten = chung.khong_dau(m.get("rel", ""))
    g = 0 if m.get("goc") == "goi_kem" else 1
    tr = 0 if "trending" in ten else 1
    pb = 0 if any(k in ten for k in _PHO_BIEN) else 1
    return (g, tr, pb, ten)


def can_gan(muc, cache, loai_ds=None):
    """→ {loai: [muc...]} mục cần gắn (chưa có cache đúng dấu vân tay)"""
    ra = {}
    for m in muc:
        l = m.get("loai")
        if l not in THU_TU or (loai_ds and l not in loai_ds):
            continue
        if l == "nen" or l == "video":
            pass
        c = cache.get(m["id"])
        if c and c.get("dau") == _lap.dau_muc(m) and c.get("ai"):
            continue
        ra.setdefault(l, []).append(m)
    for l in ra:
        ra[l].sort(key=_uu_tien if l in ("sfx", "nhac") else (lambda m: chung.khong_dau(m.get("rel", ""))))
    return ra


def ho_bien_the(m):
    """khoá họ biến thể: cùng loại + thư mục (bỏ mp3/wav) + tên bỏ số đuôi/định dạng/copy → 'notification-alerts-01..100' là 1 họ"""
    t = chung.khong_dau(m.get("ten", ""))
    t = re.sub(r"[\(\[]?\b(mp3|wav|copy|ban sao|final)\b[\)\]]?", " ", t)
    t = re.sub(r"[\s_\-.#]*\(?\d+\)?\s*$", "", t)
    t = re.sub(r"[^a-z0-9]+", " ", t).strip()
    tm = "/".join(x for x in (m.get("rel") or "").split("/")[:-1] if chung.khong_dau(x) not in ("mp3", "wav"))
    return (m.get("loai"), m.get("goc", "bo_mua"), tm, t)


def _ho_am(muc_loai, cache):
    """→ (ho_can_gan: list[list[muc]], ke_thua: list[(muc, id_nguon)]) — họ đã có 1 thành viên được gắn thì thành viên khác kế thừa"""
    ho = {}
    for m in muc_loai:
        ho.setdefault(ho_bien_the(m), []).append(m)
    can, ke = [], []
    for k, ds in ho.items():
        co = [m for m in ds if (cache.get(m["id"]) or {}).get("ai") and cache[m["id"]].get("dau") == _lap.dau_muc(m)]
        chua = [m for m in ds if m not in co]
        if not chua:
            continue
        if co:
            ke.extend((m, co[0]["id"]) for m in chua)
        else:
            can.append(chua)
    can.sort(key=lambda ds: _uu_tien(ds[0]))
    return can, ke


def _chia(ds, k):
    return [ds[i:i + k] for i in range(0, len(ds), k)]


def ke_hoach(muc, cache, loai_ds=None, ke_thua=None):
    """→ list việc [{"loai","kieu":hinh|chu,"muc":[...]}] theo thứ tự ưu tiên. Âm thanh: mỗi phần tử "muc" là 1 HỌ (list mục).
    ke_thua (list) nhận [(muc, id_nguồn)] cho mục chỉ cần chép nghĩa từ anh em cùng họ."""
    ra = []
    can = can_gan(muc, cache, loai_ds)
    for l in THU_TU:
        ds = can.get(l) or []
        if not ds:
            continue
        if l in ("sfx", "nhac"):
            ids = {m["id"] for m in ds}
            ho, ke = _ho_am(ds + [m for m in muc if m.get("loai") == l and m["id"] not in ids and (cache.get(m["id"]) or {}).get("ai")], cache)
            if ke_thua is not None:
                ke_thua.extend(ke)
            for lo in _chia(ho, LO_AM):
                ra.append({"loai": l, "kieu": "chu", "muc": lo})
        else:
            c, h = LUOI["font"] if l == "font" else LUOI["hinh"]
            for lo in _chia(ds, c * h):
                ra.append({"loai": l, "kieu": "hinh", "muc": lo})
    return ra


def uoc(viec):
    tong, theo = 0.0, {}
    for v in viec:
        md = _model(v["loai"])
        k = (md if md in ("sonnet", "haiku", "opus") else "sonnet", v["kieu"])
        u = UOC_USD.get(k, 0.1)
        tong += u
        t = theo.setdefault(v["loai"], {"luot": 0, "muc": 0, "usd": 0.0, "model": md})
        t["luot"] += 1; t["muc"] += sum(len(x) if isinstance(x, list) else 1 for x in v["muc"]); t["usd"] = round(t["usd"] + u, 3)
    return round(tong, 2), theo


# ----------------------------------------------------------------------------- bảng ảnh
def _font_nhan(co):
    from PIL import ImageFont
    for p in (os.path.join(chung.duong("font_mac_dinh"), "BeVietnamPro-Bold.ttf"), "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"):
        try:
            return ImageFont.truetype(p, co)
        except Exception:
            pass
    return ImageFont.load_default()


def _caro(w, h, o=16):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (w, h), (58, 58, 64))
    d = ImageDraw.Draw(im)
    for y in range(0, h, o):
        for x in range(0, w, o):
            if (x // o + y // o) % 2:
                d.rectangle([x, y, x + o - 1, y + o - 1], fill=(84, 84, 92))
    return im


def _la_video(m):
    return os.path.splitext(m.get("duong", ""))[1].lower() in (".mp4", ".mov", ".webm", ".mkv", ".m4v", ".avi")


def _khung_video(m, w, h):
    """2 khung (25 % và 65 % thời lượng) đặt cạnh nhau trên nền caro (video alpha) — cache xem-truoc/<id>.hai.png"""
    from PIL import Image
    d = os.path.join(_dm(), "xem-truoc")
    os.makedirs(d, exist_ok=True)
    dich = os.path.join(d, m["id"] + ".hai.png")
    if not (os.path.isfile(dich) and os.path.getmtime(dich) >= os.path.getmtime(m["duong"])):
        dur = float((m.get("so_do") or {}).get("dur") or 0) or 4.0
        anh = []
        for i, f in enumerate((0.25, 0.65)):
            tam = os.path.join(d, f"_{m['id']}.{i}.png")
            chung.sh([chung.duong("ffmpeg"), "-v", "error", "-y", "-ss", f"{dur * f:.2f}", "-i", m["duong"], "-frames:v", "1",
                      "-vf", "scale=320:-2:flags=bilinear,format=rgba", tam], timeout=120)
            if os.path.isfile(tam):
                with Image.open(tam) as im:
                    anh.append(im.convert("RGBA"))
                os.remove(tam)
        if not anh:
            return None
        W = sum(a.width for a in anh) + 6 * (len(anh) - 1)
        H = max(a.height for a in anh)
        nen = _caro(W, H).convert("RGBA")
        x = 0
        for a in anh:
            nen.alpha_composite(a, (x, 0))
            x += a.width + 6
        nen.convert("RGB").save(dich)
    from PIL import Image as I2
    with I2.open(dich) as im:
        return im.convert("RGB").copy()


def _anh_o(m):
    """ảnh đại diện 1 mục cho ô bảng → PIL RGB/RGBA hoặc None"""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    l = m["loai"]
    if l in ("nen", "video") and _la_video(m):
        return _khung_video(m, 0, 0)
    try:
        from kho import xem_truoc
        p = xem_truoc.tao(m)
    except Exception:
        p = None
    nguon = p or (m["duong"] if l in ("icon", "nen", "anh") else None)
    if not nguon or not os.path.isfile(nguon):
        return None
    with Image.open(nguon) as im:
        im.load()
        return im.convert("RGBA") if im.mode in ("RGBA", "LA", "P") else im.convert("RGB")


def dung_bang(muc, kieu_luoi, dich, o_w=None, o_h=None):
    """bảng lưới có số thứ tự + tên tệp → dich (jpg). kieu_luoi: 'hinh' 5×6 ô vuông | 'font' 3×8 ô dài"""
    from PIL import Image, ImageDraw
    cot, hang = LUOI[kieu_luoi]
    if kieu_luoi == "font":
        o_w, o_h = o_w or 600, o_h or 146
    else:
        o_w, o_h = o_w or 256, o_h or 256
    nhan_h = 30
    pad = 6
    W, H = cot * (o_w + pad) + pad, math.ceil(len(muc) / cot) * (o_h + nhan_h + pad) + pad
    bang = Image.new("RGB", (W, H), (24, 24, 28))
    dr = ImageDraw.Draw(bang)
    f1, f2 = _font_nhan(20), _font_nhan(15)
    for i, m in enumerate(muc):
        r, c = divmod(i, cot)
        x0, y0 = pad + c * (o_w + pad), pad + r * (o_h + nhan_h + pad)
        try:
            a = _anh_o(m)
        except Exception:
            a = None
        o = Image.new("RGB", (o_w, o_h), (40, 40, 46))
        if a is not None:
            a = a.copy()
            a.thumbnail((o_w, o_h), Image.LANCZOS)
            xx, yy = (o_w - a.width) // 2, (o_h - a.height) // 2
            if a.mode == "RGBA":
                ca = _caro(a.width, a.height).convert("RGBA"); ca.alpha_composite(a)
                o.paste(ca.convert("RGB"), (xx, yy))
            else:
                o.paste(a, (xx, yy))
        else:
            ImageDraw.Draw(o).text((10, o_h // 2 - 10), "(không xem được)", font=f2, fill=(200, 120, 120))
        bang.paste(o, (x0, y0))
        so = f"#{i + 1}"
        dr.rectangle([x0, y0 + o_h, x0 + o_w, y0 + o_h + nhan_h], fill=(12, 12, 14))
        dr.text((x0 + 4, y0 + o_h + 4), so, font=f1, fill=(255, 210, 0))
        ten = m["ten"]
        sw = dr.textlength(so + " ", font=f1)
        while ten and dr.textlength(ten, font=f2) > o_w - sw - 8:
            ten = ten[:-2]
        dr.text((x0 + 4 + sw, y0 + o_h + 8), ten if ten == m["ten"] else ten + "…", font=f2, fill=(225, 225, 230))
    bang.save(dich, quality=86)
    return dich


# ----------------------------------------------------------------------------- đo âm thêm (rẻ)
def do_am_them(m):
    """3 s (sfx: đầu file; nhạc: từ 25 % bài) → {"pho_hz": trọng tâm phổ, "tan_cong_ms": thời gian tới đỉnh bao, "dot_ngot": dB/10ms}"""
    import numpy as np
    dur = float((m.get("so_do") or {}).get("dur") or 0)
    ss = max(0.0, min(dur * 0.25, dur - 3.0)) if m["loai"] == "nhac" and dur > 6 else 0.0
    sr = 22050
    cmd = [chung.duong("ffmpeg"), "-v", "error", "-ss", f"{ss:.2f}", "-t", "3", "-i", m["duong"], "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"]
    e = dict(os.environ); e.setdefault("PYTHONUTF8", "1")
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=60, env=e, creationflags=_NO)
    except Exception:
        return {}
    x = np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768.0
    if len(x) < sr // 20:
        return {}
    ra = {}
    n = 2048
    if len(x) >= n:
        k = len(x) // n
        fr = x[:k * n].reshape(k, n) * np.hanning(n)
        mag = np.abs(np.fft.rfft(fr, axis=1))
        en = mag.sum(1)
        song = en > (en.max() * 0.05)
        if song.any():
            f = np.fft.rfftfreq(n, 1 / sr)
            c = (mag[song] * f).sum(1) / np.maximum(mag[song].sum(1), 1e-9)
            ra["pho_hz"] = int(np.median(c))
    hop = int(sr * 0.01)
    k = len(x) // hop
    if k >= 3:
        env = np.sqrt((x[:k * hop].reshape(k, hop) ** 2).mean(1)) + 1e-7
        db = 20 * np.log10(env)
        dinh = int(np.argmax(db))
        nguong = db[dinh] - 40
        dau = int(np.argmax(db > nguong))
        ra["tan_cong_ms"] = int((dinh - dau) * 10)
        dd = np.diff(db[dau:dinh + 1]) if dinh > dau else np.array([db[dinh] - nguong])
        ra["dot_ngot"] = round(float(dd.max()) if len(dd) else 0.0, 1)
    return ra


# ----------------------------------------------------------------------------- lời nhắc
# 1.2.23 (K-11): lời dặn chỉ mô tả KIỂU + MIỀN giá trị, không đưa danh sách nhãn mẫu / giá trị mẫu — mô hình mô tả TÍNH CHẤT thấy/đo được;
# 'cong_dung' tự do (không neo theo một lối dựng). Nhãn chuẩn để lọc (nếu cần) phải đến từ hồ sơ kênh / người dùng, không từ mã.
SYS = ("Bạn là biên tập viên kho tài nguyên của một app dựng video tiếng Việt. Nhiệm vụ: mô tả ngắn gọn, chính xác TÍNH CHẤT "
       "của từng tài nguyên (thấy gì / nghe như gì, cảm xúc, năng lượng) để AI đạo diễn tra cứu bằng tiếng Việt. Không gán sẵn một "
       "phong cách dựng nào. Chỉ trả về MỘT mảng JSON hợp lệ NGAY TRONG CÂU TRẢ LỜI "
       "(không markdown, không giải thích). TUYỆT ĐỐI KHÔNG dùng công cụ Write/ghi file — Read chỉ để mở ảnh. Tiếng Việt có dấu đầy đủ.")
CD_TU_DO = ('"cong_dung":[0-4 cụm tự viết (có thể rỗng): tài nguyên này hợp với khoảnh khắc / vai trò nào trong video, suy từ chính '
            'tính chất của nó — tự đặt chữ, không theo danh sách nào]')


def _de_hinh(loai, ten_bang, dong):
    if loai == "font":
        return (f"Dùng công cụ Read mở ảnh `{ten_bang}` (trong thư mục làm việc). Ảnh là bảng mẫu FONT, mỗi ô có số `#n` + tên tệp; "
                "dòng trên của ô là tên họ font viết bằng chính font đó, dòng dưới là câu tiếng Việt có dấu (ô vuông/thiếu dấu = font thiếu dấu).\n"
                "Thông tin thêm từng ô (đậm/nghiêng/đủ dấu do máy đo):\n" + dong + "\n\n"
                "Trả mảng JSON, MỖI ô một phần tử, đúng khoá: "
                '{"so":n,"mo_ta":"≤12 từ tiếng Việt","tu_khoa":[5-10 từ Việt+Anh],'
                '"phong_cach":[1-4 cụm tự mô tả hình dạng nét chữ thấy trong ảnh, theo các trục: có chân hay không, độ dày nét, độ rộng, '
                'nét tay hay dựng hình],'
                '"hop_vai":["tieu_de","nhan","phu_de"] (chọn các vai hợp),"de_doc":1-5 (5 = đọc phụ đề trên điện thoại rất dễ),"cam_xuc":["..."]}')
    if loai == "lut":
        return (f"Dùng công cụ Read mở ảnh `{ten_bang}`. Ảnh là bảng LUT màu: mỗi ô là 1 khung hình chia đôi — TRÁI = gốc, PHẢI = sau khi áp LUT; "
                "dưới ô có số `#n` + tên tệp. LUT có chữ log/slog/s-log/apple log/rec709 trong tên là LUT CHUYỂN máy quay log → thường: "
                "ghi cong_dung \"chuyển log sang thường\" và đừng chấm theo ảnh (ảnh gốc không phải log).\nThông tin thêm:\n" + dong + "\n\n"
                "Trả mảng JSON, MỖI ô một phần tử: "
                '{"so":n,"mo_ta":"≤14 từ: tông màu sau khi áp","tu_khoa":[5-10 từ Việt+Anh],"cam_xuc":["..."],'
                + CD_TU_DO + ',"phong_cach":[1-4 cụm tự mô tả tông / chất màu thấy được],'
                '"mau_chu_dao":"tên màu tiếng Việt","nang_luong":1-5}')
    loai_txt = {"icon": "ICON / NHÂN VẬT (PNG nền trong suốt hiển thị trên caro)", "nen": "NỀN / LỚP PHỦ (ảnh tĩnh hoặc video; video hiện 2 khung cạnh nhau)",
                "video": "VIDEO", "anh": "ẢNH"}.get(loai, loai)
    return (f"Dùng công cụ Read mở ảnh `{ten_bang}` (trong thư mục làm việc). Ảnh là bảng {loai_txt}; mỗi ô có số `#n` + tên tệp. "
            "Nền caro = vùng trong suốt (lớp phủ alpha).\nThông tin thêm từng ô (kích thước, video/ảnh, alpha):\n" + dong + "\n\n"
            "Trả mảng JSON, MỖI ô một phần tử, đúng khoá: "
            '{"so":n,"mo_ta":"≤14 từ tiếng Việt, nói rõ thấy gì","tu_khoa":[5-12 từ Việt+Anh, gồm vật thể/cảm xúc/màu],"cam_xuc":["..."],'
            + CD_TU_DO + ','
            '"phong_cach":[1-4 cụm tự mô tả phong cách hình ảnh thấy được],"mau_chu_dao":"tên màu tiếng Việt",'
            '"nang_luong":1-5,"hop_khung":"doc|ngang|ca_hai"}. hop_khung theo tỉ lệ + bố cục (nền ngang vẫn có thể "ca_hai" nếu cắt dọc được).')


def _de_am(loai, dong):
    if loai == "nhac":
        mo = "NHẠC (không nghe được: suy từ thư mục, tên, số đo — BPM, LUFS, độ sáng phổ Hz ở đoạn 25 % bài)"
    else:
        mo = ("HIỆU ỨNG ÂM (SFX) (không nghe được: suy từ thư mục, tên, số đo — dài, đỉnh dB, độ sáng phổ Hz [cao = chói/sắc, thấp = trầm], "
              "tấn công ms [nhỏ = bật/đập ngay, lớn = dâng dần])")
    return (f"Dữ liệu stdin là danh sách {mo}. Mỗi dòng: `#n | thư mục | tên | số đo`.\n"
            "Trả mảng JSON, MỖI dòng một phần tử (đủ mọi #n), đúng khoá: "
            '{"so":n,"mo_ta":"≤12 từ tiếng Việt: nghe như thế nào","tu_khoa":[5-10 từ Việt+Anh],"cam_xuc":[cảm xúc gợi ra],'
            + CD_TU_DO + ',"nang_luong":1-5}. '
            "Không bịa: nếu tên mơ hồ thì dựa vào thư mục + số đo, mô tả thận trọng. 1.4.2: SỐ ĐO THẮNG TÊN TỆP — tên tệp có thể sai "
            "(tệp «tuoi-sang» mà phổ < 300 Hz, tấn công > 1 s là pad trầm, KHÔNG phải tươi vui); cảm xúc phải khớp số đo, không suy từ chữ trong tên.")


def _dong_hinh(muc):
    ra = []
    for i, m in enumerate(muc):
        sd = m.get("so_do") or {}
        bits = [f"#{i + 1}", m["ten"]]
        if m["loai"] == "font":
            bits += [f"đậm {sd.get('dam', '?')}", "nghiêng" if sd.get("nghieng") else "", "đủ dấu" if sd.get("du_dau") else "THIẾU DẤU", sd.get("ho", "")]
        else:
            if sd.get("w"):
                bits.append(f"{sd['w']}x{sd['h']}")
            if _la_video(m):
                bits.append(f"video {sd.get('dur', 0):.0f}s")
            if sd.get("alpha"):
                bits.append("alpha")
            bits.append("/".join((m.get("rel") or "").split("/")[-3:-1]))
        ra.append(" | ".join(b for b in bits if b))
    return "\n".join(ra)


def _khoang(vals, fmt):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    a, b = min(vals), max(vals)
    return fmt(a) if fmt(a) == fmt(b) else f"{fmt(a)}–{fmt(b)}"


def _dong_am(ho_ds):
    """ho_ds: list họ (list mục). Họ nhiều biến thể ghi 1 dòng kèm số biến thể + khoảng số đo"""
    ra = []
    for i, ho in enumerate(ho_ds):
        ho = ho if isinstance(ho, list) else [ho]
        m = ho[0]
        sds = [x.get("so_do") or {} for x in ho]
        tm = "/".join([p for p in (m.get("rel") or "").split("/")[:-1] if chung.khong_dau(p) not in ("mp3", "wav")][-2:])
        so = []
        d = _khoang([float(s["dur"]) for s in sds if s.get("dur") is not None],
                    lambda d: f"{int(d // 60)}:{int(d % 60):02d}" if d >= 60 else f"{d:.1f}s")
        for v in (d,
                  _khoang([s.get("bpm") for s in sds], lambda x: f"{x}BPM"),
                  _khoang([s.get("lufs") for s in sds], lambda x: f"{x}LUFS"),
                  _khoang([s.get("peak") for s in sds], lambda x: f"đỉnh {x}dB"),
                  _khoang([s.get("pho_hz") for s in sds], lambda x: f"phổ {x}Hz"),
                  _khoang([s.get("tan_cong_ms") for s in sds], lambda x: f"tấn công {x}ms")):
            if v:
                so.append(v)
        ten = m["ten"] if len(ho) == 1 else f"{m['ten']} (+{len(ho) - 1} biến thể cùng họ)"
        ra.append(f"#{i + 1} | {tm} | {ten} | {' '.join(so)}")
    return "\n".join(ra)


# ----------------------------------------------------------------------------- nhận dạng lỗi Claude (K-10)
LOI_DUNG_NGAY = ("het_luot", "chua_dang_nhap")                      # chờ trong lượt không ích gì → dừng cả lần gắn nghĩa, báo rõ
LOI_THU_LAI = ("gioi_han_toc", "qua_tai", "loi_may_chu", "loi_mang")  # tạm thời → chờ rồi gọi lại lượt đó
CHO_THU_LAI = (60, 120)                                              # giây chờ trước lần gọi lại thứ 1, 2 (rồi dừng hẳn, báo rõ)
_DP_LOI = [("het_luot", re.compile(r"usage limit|limit reached|quota|out of (extra )?usage|session limit|weekly limit|hit your .{0,20}limit", re.I)),
           ("chua_dang_nhap", re.compile(r"not logged in|/login|invalid api key|authentication_error|\b401\b|unauthori[sz]ed", re.I)),
           ("gioi_han_toc", re.compile(r"rate_limit_error|rate limit|\b429\b|too many requests", re.I)),
           ("qua_tai", re.compile(r"overloaded|\b529\b", re.I)),
           ("loi_mang", re.compile(r"ENOTFOUND|ECONNRESET|ECONNREFUSED|ETIMEDOUT|EAI_AGAIN|ENETUNREACH|fetch failed|Connection error|getaddrinfo|\b(502|503|504)\b", re.I)),
           ("loi_may_chu", re.compile(r"API Error:?\s*5\d\d|internal server error|\bapi_error\b", re.I))]
_NHAN_DIEN = {}


def _bo_nhan_dien():
    """(phan_loai_loi, gio_mo_lai) — MỘT bộ nhận dạng chung của Studio (studio/dong_co.py, nạp qua v3/ai/dong_co._nhan_dien);
    nạp lỗi → bộ dự phòng tối thiểu ở đây, ghi nhật ký lý do một lần."""
    if "f" not in _NHAN_DIEN:
        try:
            from ai import dong_co as _dc
            _NHAN_DIEN["f"] = _dc._nhan_dien()
        except Exception as ex:
            chung.log(None, f"(gắn nghĩa: không nạp được bộ nhận dạng lỗi Claude của Studio ({type(ex).__name__}: {str(ex)[:120]}) — dùng bộ dự phòng)")
            _NHAN_DIEN["f"] = (lambda s: next((k for k, r in _DP_LOI if r.search(s or "")), None), lambda s: None)
    return _NHAN_DIEN["f"]


def loai_loi(loi):
    """chuỗi lỗi của goi_claude → 'het_luot' | 'chua_dang_nhap' | 'gioi_han_toc' | 'qua_tai' | 'loi_mang' | 'loi_may_chu' | None"""
    if not loi or loi == "TIMEOUT":
        return None
    try:
        return _bo_nhan_dien()[0](loi)
    except Exception as ex:
        chung.log(None, f"(gắn nghĩa: nhận dạng lỗi hỏng {type(ex).__name__}: {ex})")
        return None


def cau_dung(loai, loi="", da_gan=0):
    """câu tiếng Việt báo người dùng vì sao gắn nghĩa dừng + làm gì tiếp"""
    giu = f"Phần đã gắn ({da_gan} mục) đã lưu; bấm '✦ Gắn nghĩa AI' lại để làm tiếp phần còn lại (không gọi lại phần đã xong)."
    if loai == "het_luot":
        mo = None
        try:
            ep = _bo_nhan_dien()[1](loi or "")
            mo = time.strftime("%H:%M %d/%m", time.localtime(ep)) if ep else None
        except Exception:
            mo = None
        return ("Tài khoản Claude tạm hết lượt (giới hạn theo gói)" + (f" — mở lại lúc {mo}" if mo else "") +
                ". Đã dừng gắn nghĩa để không gọi tiếp vô ích. " + giu)
    if loai == "chua_dang_nhap":
        return "Claude Code chưa đăng nhập hoặc phiên đăng nhập đã hết hạn — đăng nhập lại (nút 'Đăng nhập Claude' trong Studio). " + giu
    if loai == "loi_mang":
        return "Mất mạng khi gọi Claude (đã chờ và thử lại) — kiểm tra mạng / proxy. " + giu
    if loai in ("gioi_han_toc", "qua_tai", "loi_may_chu"):
        return "Máy chủ Claude đang quá tải / giới hạn tốc độ (đã chờ và thử lại) — đợi ít phút. " + giu
    if loai == "khong_co_claude":
        return f"Không chạy được Claude Code ({loi}). " + giu
    if loai == "o_day":
        return f"Ổ đĩa đầy — không ghi được bảng ảnh / kết quả ({loi}). Dọn bớt ổ rồi bấm lại. " + giu
    if loai == "loi_lap_lai":
        return f"Gắn nghĩa lỗi liên tiếp nhiều lượt ({loi}) — đã dừng để không tốn lượt vô ích. " + giu
    if loai == "kho_tat":
        return ("Kho đang tắt (Studio tắt / khởi động lại / cập nhật) — đã dừng gắn nghĩa, không gọi thêm Claude. " + giu)
    if loai == "studio_dung":
        return ("Studio đang dựng video (hoặc có việc đang chờ lượt Claude) — tạm dừng gắn nghĩa để không tranh lượt Claude với việc dựng. "
                + giu)
    return (loi or "lỗi không rõ") + ". " + giu


def studio_dang_dung(toi_da=3):
    """K-10: Studio (cùng máy, cổng STUDIO_PORT) có việc dựng đang chạy / đang chờ lượt Claude không?
    → (True | False | None, mô tả). None = không hỏi được (Studio không chạy, chạy tay từ dòng lệnh) → không chặn.
    Gọi thẳng 127.0.0.1, BỎ QUA proxy hệ thống (HTTP_PROXY công ty không được chặn đường nội bộ)."""
    import urllib.request
    cong = str(os.environ.get("STUDIO_PORT") or "4777").strip()
    if not cong.isdigit():
        return None, f"STUDIO_PORT không hợp lệ ({cong!r})"
    try:
        mo = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with mo.open(f"http://127.0.0.1:{cong}/api/tong-quan", timeout=toi_da) as r:
            j = json.loads(r.read().decode("utf-8", "replace"))
    except Exception as ex:
        return None, f"không hỏi được Studio ({type(ex).__name__})"
    dc = (j or {}).get("dong_co") or {}
    dang, cho = dc.get("dang_chay") or {}, dc.get("dang_cho") or {}
    if dang or cho:
        return True, f"{len(dang)} việc đang dựng, {len(cho)} việc đang chờ lượt"
    return False, "Studio rảnh"


# ----------------------------------------------------------------------------- tiến trình claude con (T4-11)
_CON = set()                 # Popen claude đang chạy trong tiến trình này
_CON_KHOA = threading.Lock()
_DANG_TAT = threading.Event()   # T4-11 (vòng 2): don_con() đã chạy → goi_claude từ chối bật claude mới
_DUNG_EVS = set()            # cờ dừng (threading.Event) của các lần chay() đang chạy — don_con đặt hết để huỷ việc trong hàng
# POSIX: claude chạy dưới một "người canh" nhỏ (python -I -c _CANH <pid kho> <lệnh claude…>) ở phiên/nhóm riêng. Người canh cứ 1 s
# xem tiến trình cha còn không (getppid đổi = kho đã chết, kể cả bị SIGKILL / killpg nhóm khác) → giết cả nhóm (claude + con của nó).
# macOS không có Job Object; không có người canh thì claude ở phiên riêng sẽ mồ côi chạy tiếp và tính tiền.
_CANH = r"""
import os, sys, time, signal, subprocess
cha = int(sys.argv[1])
p = None
def giet(*_):
    try:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        os.killpg(0, signal.SIGTERM)
    except OSError:
        pass
    han = time.time() + 5
    while time.time() < han:
        try:
            if p is None or p.poll() is not None:
                break
        except Exception:
            pass
        time.sleep(0.1)
    try:
        os.killpg(0, signal.SIGKILL)
    except OSError:
        pass
    os._exit(143)
signal.signal(signal.SIGTERM, giet)
signal.signal(signal.SIGHUP, giet)
try:
    p = subprocess.Popen(sys.argv[2:])
except OSError as e:
    sys.stderr.write("[gan_nghia] KHONG_CHAY_DUOC: %s: %s\n" % (sys.argv[2], e))
    sys.stderr.flush()
    os._exit(127)
while True:
    try:
        rc = p.wait(timeout=1)
        break
    except subprocess.TimeoutExpired:
        if os.getppid() != cha:
            giet()
sys.exit(rc if rc >= 0 else 128 - rc)
"""
_DAU_KHONG_CHAY = "[gan_nghia] KHONG_CHAY_DUOC:"
_JOB = {}                    # Windows: Job Object KILL_ON_JOB_CLOSE (tạo 1 lần)


def _job_windows():
    """Windows: một Job Object 'giết mọi tiến trình con khi đóng' cho tiến trình này. Tiến trình kho (server_thu) bị tắt kiểu nào
    (TerminateProcess, Studio bị giết cứng) thì handle job đóng theo → hệ điều hành giết luôn claude con — không còn claude mồ côi
    chạy tiếp và tính tiền. Không tạo được → None (ghi nhật ký; vẫn còn dọn khi thoát bình thường)."""
    if os.name != "nt":
        return None
    if "h" in _JOB:
        return _JOB["h"]
    h = None
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateJobObjectW.restype = wintypes.HANDLE
        k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        k32.SetInformationJobObject.restype = wintypes.BOOL
        k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]

        class _IO(ctypes.Structure):
            _fields_ = [(t, ctypes.c_ulonglong) for t in ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                                                          "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

        class _CoBan(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]

        class _MoRong(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", _CoBan), ("IoInfo", _IO), ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]
        job = k32.CreateJobObjectW(None, None)
        if not job:
            raise OSError(ctypes.get_last_error(), "CreateJobObjectW")
        tt = _MoRong()
        tt.BasicLimitInformation.LimitFlags = 0x2000             # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not k32.SetInformationJobObject(job, 9, ctypes.byref(tt), ctypes.sizeof(tt)):   # 9 = JobObjectExtendedLimitInformation
            raise OSError(ctypes.get_last_error(), "SetInformationJobObject")
        h = job
    except Exception as ex:
        chung.log(None, f"(gắn nghĩa: không tạo được Job Object Windows ({type(ex).__name__}: {ex}) — claude con chỉ được dọn khi kho thoát bình thường)")
    _JOB["h"] = h
    return h


def _gan_job(p):
    """Windows: đưa tiến trình claude vào Job Object (False nếu không được — đã ghi nhật ký)"""
    h = _job_windows()
    if not h:
        return False
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.AssignProcessToJobObject.restype = wintypes.BOOL
        k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        if k32.AssignProcessToJobObject(h, int(p._handle)):
            return True
        chung.log(None, f"(gắn nghĩa: không gắn được claude pid {p.pid} vào Job Object — mã {ctypes.get_last_error()})")
    except Exception as ex:
        chung.log(None, f"(gắn nghĩa: gắn Job Object lỗi {type(ex).__name__}: {ex})")
    return False


def _giet_cay(p):
    """giết claude + mọi tiến trình con của nó (POSIX: cả nhóm phiên riêng của người canh; Windows: taskkill /T)"""
    if p.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, timeout=20, creationflags=_NO)
        else:
            import signal
            os.killpg(p.pid, signal.SIGTERM)
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
    except (OSError, subprocess.SubprocessError) as ex:
        chung.log(None, f"(gắn nghĩa: giết cây tiến trình claude pid {p.pid} lỗi {ex} — giết riêng tiến trình chính)")
    if p.poll() is None:
        try:
            p.kill()
        except OSError:
            pass


def don_con():
    """kho đang thoát (sys.exit sau SIGTERM, tắt bình thường): ĐẶT CỜ 'đang tắt' rồi giết mọi claude con còn chạy. Gọi nhiều lần vô hại.
    T4-11 (vòng 2): cờ làm goi_claude từ chối bật claude MỚI (ném KhoDangTat) và mọi lần chay() đang chạy được đặt cờ dừng — trước đây
    concurrent.futures lúc tắt vẫn chạy hết việc trong hàng, mỗi việc dựng bảng + bật claude mới (tính tiền), kho không thoát được."""
    with _CON_KHOA:
        _DANG_TAT.set()
        ds = list(_CON)
        evs = list(_DUNG_EVS)
    for ev in evs:
        ev.set()
    for p in ds:
        _giet_cay(p)


try:                     # chạy TRƯỚC khi concurrent.futures chờ luồng làm việc lúc tắt (luồng đang chờ claude tới 900 s)
    threading._register_atexit(don_con)
except Exception:        # Python không có hàm này → atexit thường (chạy sau khi các luồng xong)
    import atexit
    atexit.register(don_con)


# ----------------------------------------------------------------------------- gọi Claude
def goi_claude(lenh, stdin_txt, model, thu_muc, ngan_sach_luot=0.8, timeout=900):
    """→ (ket_qua_text, usd, giay, loi)
    1.2.23 (T4-11): claude chạy bằng Popen có quản đời sống — POSIX: dưới người canh _CANH ở phiên/nhóm riêng (hết giờ → giết cả nhóm;
    kho chết kiểu gì → người canh thấy cha đổi, giết claude); Windows: Job Object giết theo khi tiến trình kho chết; mọi con được ghi sổ
    và giết khi kho thoát (don_con). Kho đang tắt → ném KhoDangTat (không bật claude mới)."""
    cmd = _lenh_claude() + ["-p", lenh, "--output-format", "json", "--model", model,
           "--tools", "Read,Write", "--allowedTools", "Read,Write", "--add-dir", thu_muc,
           "--strict-mcp-config", "--no-session-persistence", "--system-prompt", SYS,
           "--max-budget-usd", str(ngan_sach_luot)]
    e = dict(os.environ); e.setdefault("PYTHONUTF8", "1"); e.setdefault("PYTHONIOENCODING", "utf-8")
    e.setdefault("MAX_THINKING_TOKENS", "0")          # việc gắn nhãn không cần suy nghĩ dài: tắt thinking ≈ −45 % chi phí
    t0 = time.time()
    if _DANG_TAT.is_set():
        raise KhoDangTat("kho đang tắt — không gọi Claude mới")
    chay_cmd = cmd
    if os.name != "nt":                                   # POSIX: qua người canh (giết claude khi kho chết, kể cả SIGKILL)
        if sys.executable:
            chay_cmd = [sys.executable, "-I", "-c", _CANH, str(os.getpid())] + cmd
        else:
            chung.log(None, "(gắn nghĩa: không biết đường Python — chạy claude không có người canh; kho bị giết cứng thì claude có thể chạy tiếp)")
    try:
        p = subprocess.Popen(chay_cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=thu_muc, env=e,
                             creationflags=_NO, start_new_session=(os.name != "nt"))
    except OSError as ex:
        raise KhongCoClaude(f"không chạy được {chay_cmd[0]}: {ex}")
    with _CON_KHOA:
        _CON.add(p)
        tat = _DANG_TAT.is_set()                          # don_con chạy đúng lúc đang bật → tự giết, không để sót
    if os.name == "nt":
        _gan_job(p)
    try:
        if tat:
            _giet_cay(p)
        try:
            out_b, err_b = p.communicate(input=(stdin_txt or "").encode("utf-8"), timeout=timeout)
        except subprocess.TimeoutExpired:
            _giet_cay(p)
            try:
                p.communicate(timeout=30)
            except (subprocess.SubprocessError, OSError, ValueError):
                pass
            if _DANG_TAT.is_set():
                raise KhoDangTat("kho đang tắt — claude đang chạy đã bị dừng")
            return "", 0.0, time.time() - t0, "TIMEOUT"
    finally:
        with _CON_KHOA:
            _CON.discard(p)
    rc = p.returncode
    out = (out_b or b"").decode("utf-8", "replace")
    err = (err_b or b"").decode("utf-8", "replace")
    if rc != 0 and _DANG_TAT.is_set():                    # bị don_con giết lúc kho tắt (không phải lỗi Claude) → dừng cả lần, báo đúng lý do
        raise KhoDangTat(f"kho đang tắt — claude đang chạy đã bị dừng (mã thoát {rc})")
    if rc == 127 and _DAU_KHONG_CHAY in err:              # người canh (POSIX) không bật được claude
        raise KhongCoClaude(err.split(_DAU_KHONG_CHAY, 1)[1].strip()[:300])
    try:
        j = json.loads(out.strip().splitlines()[-1] if out.strip() else "{}")
    except Exception:
        try:
            j = json.loads(out)
        except Exception:
            return "", 0.0, time.time() - t0, (f"Claude Code không trả JSON (mã thoát {rc}): "
                                              + (out.strip()[-300:] + " | " if out.strip() else "") + err.strip()[-300:])
    if not isinstance(j, dict):
        return "", 0.0, time.time() - t0, f"Claude Code trả dữ liệu lạ (mã thoát {rc}): {out.strip()[-200:]}"
    if not j and rc != 0:
        return "", 0.0, time.time() - t0, f"Claude Code thoát mã {rc}, không có kết quả: {err.strip()[-300:]}"
    usd = float(j.get("total_cost_usd") or 0)
    loi = None if not j.get("is_error") else (j.get("subtype") or "lỗi") + ": " + str(j.get("result") or "")[:300]
    if loi and err.strip():                              # K-10: stderr có thể mang lý do thật (mất mạng, hết phiên) — đưa vào để nhận dạng
        loi += " | " + err.strip()[-200:]
    return j.get("result") or "", usd, time.time() - t0, loi


def _tach_json(txt):
    txt = (txt or "").strip()
    txt = re.sub(r"^```(?:json)?|```$", "", txt, flags=re.M).strip()
    a, b = txt.find("["), txt.rfind("]")
    if a >= 0 and b > a:
        for thu in (txt[a:b + 1], re.sub(r",\s*([\]}])", r"\1", txt[a:b + 1])):
            try:
                ds = json.loads(thu)
                if isinstance(ds, list):
                    return [x for x in ds if isinstance(x, dict)]
            except Exception:
                pass
    return _tung_doi_tuong(txt)


def _cuu_tu_file(thu, t0, so_muc=None):
    """file .json mô hình tự ghi vào thư mục làm việc (RIÊNG của việc này — T4-10) sau t0 → danh sách phần tử (file được đổi tên .da-cuu).
    1.2.23 (T4-10): so_muc → chỉ nhận tệp mà mọi 'so' nằm trong 1..so_muc và không nhiều phần tử hơn số mục (tệp của việc khác / lệch
    bảng thì bỏ, ghi nhật ký) — nghĩa sai lưu theo dấu vân tay sẽ không bao giờ được gắn lại."""
    ra = []
    for f in sorted(os.listdir(thu)):
        p = os.path.join(thu, f)
        try:
            if not f.lower().endswith(".json") or os.path.getmtime(p) < t0 - 1:
                continue
            with open(p, encoding="utf-8") as fh:
                ds = _tach_json(fh.read())
        except (OSError, UnicodeDecodeError) as e:
            chung.log(None, f"(gắn nghĩa: không đọc được tệp {f} để cứu kết quả: {e})")
            continue
        if not ds:
            continue
        if so_muc is not None:
            try:
                so = [int(x.get("so")) for x in ds]
            except (TypeError, ValueError):
                so = [0]
            if len(ds) > so_muc or not all(1 <= n <= so_muc for n in so):
                chung.log(None, f"(gắn nghĩa: bỏ tệp {f} — {len(ds)} phần tử / số thứ tự không khớp bảng {so_muc} ô)")
                continue
        ra.extend(ds)
        try:
            os.replace(p, p + ".da-cuu")
        except OSError as e:
            chung.log(None, f"(gắn nghĩa: không đổi tên được {f} sau khi cứu: {e})")
    return ra


def _tung_doi_tuong(txt):
    """cứu từng {…} cấp 1 (mảng bị cắt cụt / 1 phần tử hỏng không làm mất cả lô)"""
    ra, sau, bat, i0, trong_chuoi, thoat = [], 0, False, 0, False, False
    for i, ch in enumerate(txt):
        if trong_chuoi:
            if thoat:
                thoat = False
            elif ch == "\\":
                thoat = True
            elif ch == '"':
                trong_chuoi = False
            continue
        if ch == '"':
            trong_chuoi = True
        elif ch == "{":
            if sau == 0:
                i0 = i
            sau += 1
        elif ch == "}" and sau > 0:
            sau -= 1
            if sau == 0:
                try:
                    x = json.loads(txt[i0:i + 1])
                    if isinstance(x, dict) and "so" in x:
                        ra.append(x)
                except Exception:
                    pass
    return ra


def _chuan(x, loai):
    """chuẩn hoá 1 phần tử AI trả về"""
    def ds(v, n=12):
        if isinstance(v, str):
            v = [v]
        return [chung.NFC(str(t)).strip() for t in (v or []) if str(t).strip()][:n]
    ai = {"mo_ta": chung.NFC(str(x.get("mo_ta") or "")).strip()[:160], "tu_khoa": ds(x.get("tu_khoa"), 14)}
    for k in ("cam_xuc", "cong_dung", "phong_cach", "hop_vai"):
        if x.get(k):
            ai[k] = ds(x.get(k), 6)
    if x.get("mau_chu_dao"):
        ai["mau_chu_dao"] = chung.NFC(str(x["mau_chu_dao"]))[:40]
    for k in ("nang_luong", "de_doc"):
        try:
            if x.get(k) is not None:
                ai[k] = max(1, min(5, int(round(float(x[k])))))
        except Exception:
            pass
    hk = chung.khong_dau(str(x.get("hop_khung") or ""))
    if hk:
        ai["hop_khung"] = "doc" if hk.startswith("doc") else "ngang" if hk.startswith("ngang") else "ca_hai"
    if "hop_vai" in ai:
        ai["hop_vai"] = [chung.khong_dau(v).replace(" ", "_") for v in ai["hop_vai"]]
    return ai


def _thu_tho():
    """T4-09: kết quả AI thô đã trả tiền mà chưa ghi được vào csdl — lần sau dùng lại, không gọi lại Claude"""
    d = os.path.join(_dm(), "bang-ai", "tho")
    os.makedirs(d, exist_ok=True)
    return d


def _phang(v):
    return [m for x in v["muc"] for m in (x if isinstance(x, list) else [x])]


def _khoa_viec(v):
    """dấu của 1 việc: loại + model + (id, dấu vân tay) mọi mục — đổi mục / đổi tệp → dấu khác → không dùng lại kết quả cũ"""
    s = v["loai"] + "|" + _model(v["loai"]) + "|" + "|".join(f"{m.get('id')}:{_lap.dau_muc(m)}" for m in _phang(v))
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:16]


def _don_tho(ngay=30):
    """bỏ kết quả thô quá `ngay` ngày (việc đã đổi thành phần, không bao giờ khớp lại)"""
    try:
        d = _thu_tho()
        for f in os.listdir(d):
            p = os.path.join(d, f)
            if os.path.isfile(p) and time.time() - os.path.getmtime(p) > ngay * 86400:
                os.remove(p)
    except OSError as e:
        chung.log(None, f"(gắn nghĩa: dọn kết quả thô cũ lỗi {e})")


def lam_viec(v, so_viec, cache, ngan_sach_con, dung_ev=None):
    """chạy 1 việc (1 bảng ảnh hoặc 1 lô âm) → (số mục đã gắn, usd, lỗi | None, loại lỗi Claude | None).
    1.2.23 (K-10): lỗi Claude tạm thời (quá tải / giới hạn tốc độ / 5xx / mạng) → chờ CHO_THU_LAI rồi gọi lại lượt này; hết lượt /
    chưa đăng nhập → trả loại lỗi để chay() dừng cả lần. dung_ev (threading.Event) đặt → không chờ / không gọi lại nữa.
    1.2.23 (T4-09): Claude trả kết quả → ghi NGAY bang-ai/tho/<loai>-<dấu việc>.json + nhật ký chi phí, rồi mới ghi csdl; ghi csdl hỏng
    → lần sau cùng việc dùng lại tệp thô (không gọi lại, không trả tiền hai lần). Ghi csdl xong mới xoá tệp thô."""
    loai, muc = v["loai"], v["muc"]
    model = _model(loai)
    thu = None
    phang = _phang(v)
    p_tho = os.path.join(_thu_tho(), f"{loai}-{_khoa_viec(v)}.json")
    tho = chung.doc_json(p_tho, None) if os.path.isfile(p_tho) else None
    ten, lenh, stdin = None, "", ""
    usd, giay, lo, loi, kq = 0.0, 0.0, None, None, ""
    if isinstance(tho, dict) and tho.get("kq"):
        kq = tho["kq"]
        for m in phang:
            d = (tho.get("do") or {}).get(m.get("id"))
            if d:
                m.setdefault("so_do", {}).update(d)
                m["_do"] = d
        chung.log(None, f"(gắn nghĩa {loai}-{so_viec:03d}: dùng lại kết quả AI đã trả lúc {tho.get('luc')} — không gọi lại Claude)")
        ds = _tach_json(kq)
    else:
        thu = _thu_viec(loai, so_viec)
        if v["kieu"] == "hinh":
            ten = f"{loai}-{so_viec:03d}.jpg"
            dung_bang(muc, "font" if loai == "font" else "hinh", os.path.join(thu, ten))
            lenh = _de_hinh(loai, ten, _dong_hinh(muc))
        else:
            can_do = [m for m in phang if "pho_hz" not in (m.get("so_do") or {})]
            if can_do:
                with ThreadPoolExecutor(max_workers=6) as ex:
                    for m, d in zip(can_do, ex.map(do_am_them, can_do)):
                        if d:
                            m.setdefault("so_do", {}).update(d)
                            m["_do"] = d
            lenh = _de_am(loai, "")
            stdin = _dong_am(muc)
        t_goi = time.time()
        for lan in range(len(CHO_THU_LAI) + 1):
            if dung_ev is not None and dung_ev.is_set() and lan:
                break
            kq, u1, g1, loi = goi_claude(lenh, stdin, model, thu, ngan_sach_luot=min(1.0, max(0.2, ngan_sach_con)))
            usd += u1; giay += g1
            lo = loai_loi(loi) if loi else None
            if lo in LOI_THU_LAI and lan < len(CHO_THU_LAI):
                cho = CHO_THU_LAI[lan]
                chung.log(None, f"(gắn nghĩa {loai}-{so_viec:03d}: Claude báo {lo} — chờ {cho} s rồi gọi lại)")
                if dung_ev is not None:
                    if dung_ev.wait(cho):
                        break
                else:
                    time.sleep(cho)
                continue
            break
        ds = _tach_json(kq)
        if not ds:                                          # mô hình lỡ ghi JSON ra file thay vì trả lời → cứu từ file
            ds = _cuu_tu_file(thu, t_goi, so_muc=len(muc))
        # T4-09: chi phí ghi NGAY (tiền đã trả dù bước sau hỏng) + kết quả thô để cứu lần sau
        _nhat_ky_chi_phi({"luc": time.strftime("%Y-%m-%d %H:%M:%S"), "loai": loai, "kieu": v["kieu"], "so_muc": len(phang),
                          "so_dong": len(muc), "gan_duoc": len(ds),
                          "model": model, "usd": round(usd, 4), "giay": round(giay, 1), "loi": loi, "loai_loi": lo})
        if ds:
            try:
                chung.ghi_json(p_tho, {"luc": time.strftime("%Y-%m-%d %H:%M:%S"), "loai": loai, "model": model,
                                       "ids": [m.get("id") for m in phang],
                                       "kq": kq if _tach_json(kq) else json.dumps(ds, ensure_ascii=False),
                                       "do": {m["id"]: m["_do"] for m in phang if m.get("_do")}})
            except OSError as e:
                chung.log(None, f"(gắn nghĩa: chưa lưu được kết quả thô {os.path.basename(p_tho)}: {e})")
                if getattr(e, "errno", None) == errno.ENOSPC:
                    raise
        if len(ds) < len(muc) * 0.9:                       # giữ bản thô để xem vì sao thiếu
            try:
                with open(os.path.join(thu, f"tho-{loai}-{so_viec:03d}.txt"), "w", encoding="utf-8") as f:
                    f.write(f"loi={loi}\n---LENH---\n{lenh}\n---STDIN---\n{stdin}\n---KQ---\n{kq}")
            except OSError as e:
                chung.log(None, f"(gắn nghĩa: không ghi được tệp chẩn đoán tho-{loai}-{so_viec:03d}.txt: {e})")
    gan, moi = 0, []
    with _khoa:
        for x in ds:
            try:
                i = int(x.get("so")) - 1
            except Exception:
                continue
            if 0 <= i < len(muc):
                ai = _chuan(x, loai)
                if not ai.get("mo_ta"):
                    continue
                ai["model"] = model
                nhom = muc[i] if isinstance(muc[i], list) else [muc[i]]
                for j, m in enumerate(nhom):
                    a2 = dict(ai)
                    if len(nhom) > 1:
                        a2["bien_the"] = f"{j + 1}/{len(nhom)}"
                    rec = {"dau": _lap.dau_muc(m), "dau2": _lap.dau_goi(m), "ai": a2, "luc": time.strftime("%Y-%m-%d %H:%M")}
                    do = m.get("_do") or {k: (m.get("so_do") or {}).get(k) for k in ("pho_hz", "tan_cong_ms", "dot_ngot") if (m.get("so_do") or {}).get(k) is not None}
                    if do:
                        rec["do"] = do
                    cache[m["id"]] = rec
                    moi.append(m["id"])
                    gan += 1
    _ghi_cache(cache, moi)                                 # ngoài khoá: thử lại khi csdl bận không chặn việc khác
    try:
        if os.path.isfile(p_tho):
            os.remove(p_tho)
    except OSError as e:
        chung.log(None, f"(gắn nghĩa: chưa xoá được kết quả thô {os.path.basename(p_tho)}: {e})")
    if thu and gan >= len(muc) * 0.9:                      # 1.2.21: đã gắn xong → xoá bảng ảnh (rác 14 MB+); 1.2.23: xoá cả thư mục việc
        try:
            shutil.rmtree(thu)
        except OSError as e:
            chung.log(None, f"(gắn nghĩa: chưa xoá được thư mục làm việc {os.path.basename(thu)}: {e})")
    return gan, usd, loi, lo


def _ke_thua(ke, cache):
    moi = []
    with _khoa:
        for m, nguon in ke:
            c = cache.get(nguon) or {}
            if not c.get("ai"):
                continue
            ai = dict(c["ai"]); ai["ke_thua"] = nguon
            rec = {"dau": _lap.dau_muc(m), "dau2": _lap.dau_goi(m), "ai": ai, "luc": time.strftime("%Y-%m-%d %H:%M")}
            sd = m.get("so_do") or {}
            if "pho_hz" not in sd and m.get("loai") in ("sfx", "nhac"):
                d = do_am_them(m)
                if d:
                    rec["do"] = d
            cache[m["id"]] = rec
            moi.append(m["id"])
        _ghi_cache(cache, moi)


def ghi_chi_muc():
    """gắn cache ai_nghia → bảng muc (trường ai + so_do âm thêm): 1.2.21 upsert CHỈ mục đổi"""
    from kho import csdl
    muc = csdl.tat_ca()
    truoc = {m["id"]: json.dumps(m, ensure_ascii=False, sort_keys=True) for m in muc}
    _lap._gan_ai_cache(muc, _dm())
    doi = [m for m in muc if json.dumps(m, ensure_ascii=False, sort_keys=True) != truoc.get(m["id"])]
    if doi:
        csdl.upsert_muc(doi)
    cm = os.path.join(_dm(), "chi-muc.json")
    tk = chung.doc_json(cm, {}) or {}
    tk["co_ai"] = sum(1 for m in muc if m.get("ai"))
    tk["ai_theo_loai"] = {}
    for m in muc:
        if m.get("ai"):
            tk["ai_theo_loai"][m["loai"]] = tk["ai_theo_loai"].get(m["loai"], 0) + 1
    tk["ai_usd"] = round(tong_chi_phi(), 3)
    tk["upsert"] = len(doi)
    chung.ghi_json(cm, tk)
    return tk


def chay(ngan_sach=3.0, loai_ds=None, toi_da=None, song_song=3, chi_uoc=False, in_ra=print, nhuong_dung=True):
    """→ {"gan","usd","chi_muc", (1.2.23) "dung": câu báo vì sao dừng sớm | None, "loai_dung"} hoặc {"viec","uoc_usd","theo"} khi chi_uoc.
    1.2.23 (K-10): hết lượt / chưa đăng nhập / mất mạng / quá tải kéo dài → DỪNG cả lần (không gọi Claude cho mọi việc còn lại), báo rõ;
    nhuong_dung=True: Studio đang dựng / có việc chờ lượt Claude → không chạy (và dừng nếu việc dựng bắt đầu giữa chừng)."""
    from kho import csdl
    if nhuong_dung and not chi_uoc:
        s, mo_ta = studio_dang_dung()
        if s:
            cau = cau_dung("studio_dung") + f" ({mo_ta})"
            in_ra("DỪNG: " + cau)
            return {"gan": 0, "usd": 0.0, "dung": cau, "loai_dung": "studio_dung"}
    muc = csdl.tat_ca()
    cache = doc_cache()
    ke = []
    viec = ke_hoach(muc, cache, loai_ds, ke)
    if ke and not chi_uoc:
        _ke_thua(ke, cache)
        in_ra(f"Kế thừa nghĩa trong họ biến thể (không gọi AI): {len(ke)} mục")
    if toi_da:
        viec = viec[:toi_da]
    usd_uoc, theo = uoc(viec)
    da_tieu = tong_chi_phi()
    in_ra(f"Kế hoạch: {len(viec)} lượt gọi AI, ước ≈ {usd_uoc} USD (đã tiêu trước đó {da_tieu:.3f} USD)")
    for l, t in theo.items():
        in_ra(f"  - {l:6s}: {t['muc']:5d} mục · {t['luot']:3d} lượt · model {t['model']} · ≈ {t['usd']} USD")
    if chi_uoc or not viec:
        return {"viec": len(viec), "uoc_usd": usd_uoc, "theo": theo}
    _don_tho()
    tieu = [0.0]
    gan_tong = [0]
    dung = threading.Event()
    ly_do = [None, ""]                 # (loại dừng, chuỗi lỗi gốc) — None khi dừng vì hết ngân sách / không dừng
    kiem_luc = [time.time()]

    def dat_dung(loai, loi=""):
        with _khoa:
            if not dung.is_set():
                ly_do[0], ly_do[1] = loai, loi or ""
                dung.set()

    loi_lien = [0]                     # T4-09: số việc lỗi (ngoại lệ) liên tiếp

    def _mot(iv):
        i, v = iv
        if _DANG_TAT.is_set():                           # T4-11: kho đang tắt → việc còn trong hàng không dựng bảng, không gọi Claude
            dat_dung("kho_tat")
        if dung.is_set():
            return v, 0, 0.0, "bỏ: " + ("hết ngân sách" if ly_do[0] is None else "đã dừng (" + ly_do[0] + ")")
        con = ngan_sach - tieu[0]
        md = _model(v["loai"])
        du = UOC_USD.get((md if md in ("sonnet", "haiku", "opus") else "sonnet", v["kieu"]), 0.1)
        if con < du * 1.3:
            with _khoa:
                dung.set()
            return v, 0, 0.0, "bỏ: hết ngân sách"
        if nhuong_dung:                                  # K-10: việc dựng bắt đầu giữa chừng → nhường lượt Claude
            with _khoa:
                hoi = time.time() - kiem_luc[0] >= 30
                if hoi:
                    kiem_luc[0] = time.time()
            if hoi and studio_dang_dung()[0]:
                dat_dung("studio_dung")
                return v, 0, 0.0, "bỏ: Studio đang dựng"
        g, u, loi, lo = lam_viec(v, i, cache, con, dung_ev=dung)
        with _khoa:
            tieu[0] += u; gan_tong[0] += g
            loi_lien[0] = 0
        if lo in LOI_DUNG_NGAY or lo in LOI_THU_LAI:      # LOI_THU_LAI tới đây = đã chờ + gọi lại mà vẫn lỗi
            dat_dung(lo, loi)
        return v, g, u, loi

    def mot(iv):
        """T4-09: một việc ném lỗi KHÔNG làm vỡ vòng — trả (v, 0, 0, 'lỗi: …'); lỗi nghiêm trọng (không có Claude Code, ổ đầy)
        hoặc 3 việc lỗi liên tiếp → dừng cả lần, huỷ việc chưa chạy."""
        try:
            return _mot(iv)
        except Exception as e:
            v = iv[1]
            chu = f"{type(e).__name__}: {e}"
            chung.log(None, f"(gắn nghĩa {v.get('loai')}-{iv[0]:03d} lỗi: {chu[:300]})")
            if isinstance(e, KhoDangTat):
                dat_dung("kho_tat", str(e))
            elif isinstance(e, KhongCoClaude):
                dat_dung("khong_co_claude", str(e))
            elif isinstance(e, OSError) and getattr(e, "errno", None) == errno.ENOSPC:
                dat_dung("o_day", chu)
            else:
                with _khoa:
                    loi_lien[0] += 1
                    lap_lai = loi_lien[0] >= 3
                if lap_lai:
                    dat_dung("loi_lap_lai", chu)
            return v, 0, 0.0, "lỗi: " + chu[:200]

    t0 = time.time()
    tk = {}
    with _CON_KHOA:                                      # T4-11: don_con (kho tắt) đặt cờ dừng của lần chạy này
        _DUNG_EVS.add(dung)
        dat_tat = _DANG_TAT.is_set()
    if dat_tat:
        dat_dung("kho_tat")
    ex = ThreadPoolExecutor(max_workers=max(1, song_song))
    try:
        fut = [ex.submit(mot, (i + 1, v)) for i, v in enumerate(viec)]
        k, da_huy = 0, False
        for f in as_completed(fut):
            if f.cancelled():
                continue
            k += 1
            v, g, u, loi = f.result()                    # mot() không ném lỗi
            in_ra(f"[{k}/{len(viec)}] {v['loai']:5s} {g}/{sum(len(x) if isinstance(x, list) else 1 for x in v['muc'])} mục · {u:.4f} USD · tổng {tieu[0]:.3f} USD"
                  + (f" · {loi}" if loi else "") + f" · {time.time() - t0:.0f}s")
            if dung.is_set() and not da_huy:             # dừng → huỷ việc chưa bắt đầu (không dựng bảng, không gọi Claude)
                da_huy = True
                n_huy = sum(1 for f2 in fut if f2.cancel())
                if n_huy:
                    in_ra(f"Đã huỷ {n_huy} việc chưa chạy.")
    finally:
        ex.shutdown(wait=True, cancel_futures=True)      # việc đang chạy có hạn (timeout lệnh) — chờ để không mất kết quả đã trả tiền
        with _CON_KHOA:
            _DUNG_EVS.discard(dung)
        try:
            tk = ghi_chi_muc()                            # T4-09: LUÔN gắn nghĩa đã lưu vào bảng muc, kể cả khi có lỗi
        except Exception as e:
            in_ra(f"LỖI: chưa gắn được nghĩa vào chỉ mục ({type(e).__name__}: {e}) — nghĩa đã lưu trong bảng ai_nghia, "
                  "lần lập / gắn nghĩa sau sẽ gắn.")
    in_ra(f"Xong: gắn {gan_tong[0]} mục, tiêu {tieu[0]:.3f} USD lần này; chỉ mục có ai: {tk.get('co_ai')} — {tk.get('ai_theo_loai')}")
    ra = {"gan": gan_tong[0], "usd": round(tieu[0], 4), "chi_muc": tk, "dung": None, "loai_dung": ly_do[0]}
    if ly_do[0]:
        ra["dung"] = cau_dung(ly_do[0], ly_do[1], gan_tong[0])
        in_ra("DỪNG: " + ra["dung"])
    return ra


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ngan-sach", type=float, default=3.0)
    ap.add_argument("--loai", default="")
    ap.add_argument("--toi-da", type=int, default=0)
    ap.add_argument("--song-song", type=int, default=3)
    ap.add_argument("--uoc", action="store_true")
    ap.add_argument("--ghi", action="store_true", help="chỉ gắn cache ai_nghia vào bảng muc (csdl)")
    ap.add_argument("--ke-ca-khi-dung", action="store_true", help="chạy cả khi Studio đang dựng video (tranh lượt Claude)")
    a = ap.parse_args()
    if a.ghi:
        print(json.dumps(ghi_chi_muc(), ensure_ascii=False))
    else:
        r = chay(a.ngan_sach, set(a.loai.split(",")) if a.loai else None, a.toi_da or None, a.song_song, a.uoc,
                 in_ra=lambda s: print(time.strftime("%H:%M:%S ") + s, flush=True), nhuong_dung=not a.ke_ca_khi_dung)
        sys.exit(2 if r.get("dung") else 0)
