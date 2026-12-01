# -*- coding: utf-8 -*-
"""Xem trước tài nguyên kho → kho-chi-muc/xem-truoc/<id>.*  (cache theo mtime nguồn)

tao(muc, ep=False, chi_muc_dir=None) → đường dẫn ảnh xem trước (png/jpg) hoặc None
    font  → PNG 900×220 nền tối, chữ sáng, bằng CHÍNH font đó (skia): tên họ + câu mẫu đủ dấu
    lut   → JPG 480×270 chia đôi trái = gốc, phải = áp LUT (ffmpeg lut3d) trên ảnh mẫu
    nhac/sfx → PNG dạng sóng 600×80 (ffmpeg → PCM → PIL)
    nen/video → JPG khung giây 1, rộng 480 (ep=True: thêm mp4 xem thử, xem thu())
    icon/anh/preset_capcut → PNG/JPG thumbnail (icon 240 giữ alpha; nền/ảnh/preset rộng 480)
nghe(muc) → file nghe thử: nhạc = mp3 64k 30 s đầu; sfx = file gốc nếu < 1 MB, nếu không chuyển mp3
thu(muc)  → mp4 480p 4 s đầu không tiếng (nen/video)

1.2.23 (T4-13): mọi tệp xem trước tạo NGUYÊN TỬ qua _ghi(): ghi ra tệp tạm cùng thư mục (`<tên>~tam-<pid>-<luồng>.<đuôi>` — dấu `~` không thể có trong id/slug kho, nên không trùng tệp cache thật),
chỉ os.replace sang tệp đích khi bước tạo xong (ffmpeg mã 0) VÀ tệp đọc lại nguyên vẹn (_nguyen_ven); lỗi/quá hạn → xoá tệp tạm, báo lỗi rõ.
Khoá theo tệp đích (trong tiến trình) cho tao/nghe/thu/mau_anh — mọi đường gọi (kho/api, lap, gan_nghia) đều đi qua.
_moi() kiểm thêm nguyên vẹn → tệp cụt của bản cũ (1.2.22) tự được tạo lại. _pcm xem mã ffmpeg → không lưu dạng sóng giả.
"""
import os, sys, re, json, time, struct, subprocess, threading, glob
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung

def _clip_mau():
    """1.2.19 (E14): clip người thật để xem thử LUT/nền — tìm trong dự án gần nhất của máy này (proxy), không trỏ cứng máy người bán"""
    import glob as _g
    try:                                           # thư mục dự án trên ổ không gắn / proxy vừa bị xoá → không làm chết import của kho/api
        ds = []
        for p in _g.glob(os.path.join(chung.duong("du_an"), "*", "cache", "proxy*.mp4")):
            try:
                ds.append((os.path.getmtime(p), p))
            except OSError:
                pass
        if ds:
            return max(ds)[1]
        for p in sorted(_g.glob(os.path.join(chung.SKILL, "tai-nguyen", "**", "*.mp4"), recursive=True))[:1]:
            return p
    except Exception:
        pass
    return ""


_CLIP = {}


def clip_mau():
    """1.2.21: tìm lười khi cần (import kho/api không quét thư mục dự án nữa); nhớ kết quả trong tiến trình"""
    if "p" not in _CLIP:
        _CLIP["p"] = _clip_mau()
    return _CLIP["p"]
CAU_MAU = "Tiếng Việt có dấu: Ấ Ệ Ở Ỡ Ữ Đ 0123 — Edit video nhanh"
MAU_NEN = (18, 18, 24)
MAU_SONG = (255, 200, 87)


TAM_CU_GIAY = 3600          # tệp tạm (*~tam-*) cũ hơn ngần này giây = sót lại của lần bị tắt/quá hạn → dọn
_da_don = set()
# vòng 2 T4-13: dấu tệp tạm dùng `~` — id kho = `<loai>.<slug>-<hash4>` (lap._tao_id), slug chỉ [a-z0-9-] (chung.slug),
# nên `~tam-` không thể trùng tệp cache thật (bản vòng 1 dùng `.tam-` trùng id «Tâm sự…» → `nhac.tam-su-ab12.png` bị dọn nhầm)
DAU_TAM = "~tam-"
_MAU_TAM = re.compile(r"~tam-\d+-\d+(\.[A-Za-z0-9]+)?$")


def _thu_muc(chi_muc_dir=None):
    d = os.path.join(chi_muc_dir or chung.duong("kho_chi_muc"), "xem-truoc")
    os.makedirs(d, exist_ok=True)
    if d not in _da_don:                       # T4-13: mỗi tiến trình dọn tệp tạm sót 1 lần / thư mục
        _da_don.add(d)
        _don_tam(d)
    return d


def _don_tam(d):
    """xoá tệp tạm xem trước sót lại (Studio bị tắt giữa lúc tạo). Tệp tạm còn mới có thể đang được tiến trình khác ghi → để yên."""
    han = time.time() - TAM_CU_GIAY
    for p in glob.glob(os.path.join(glob.escape(d), "*" + DAU_TAM + "*")):
        if not _MAU_TAM.search(os.path.basename(p)):
            continue                           # chỉ đúng dạng do _tam() sinh ra
        try:
            if os.path.getmtime(p) < han:
                os.remove(p)
        except OSError:
            pass                               # đang bị mở / vừa bị xoá: lần dọn sau xử lý; tệp *~tam-* không bao giờ được dùng làm xem trước


# ----------------------------------------------------------------------------- ghi nguyên tử (T4-13)
_khoa_tep = {}
_khoa_chinh = threading.Lock()


def _khoa(dich):
    """khoá theo tệp đích (RLock: một bước tạo gọi lồng bước khác cùng tệp không tự khoá chết)"""
    k = os.path.normcase(os.path.abspath(dich))
    with _khoa_chinh:
        return _khoa_tep.setdefault(k, threading.RLock())


def _tam(dich):
    """tệp tạm cùng thư mục, GIỮ đuôi (ffmpeg/PIL đoán định dạng theo đuôi), riêng cho tiến trình + luồng"""
    goc, duoi = os.path.splitext(dich)
    return f"{goc}{DAU_TAM}{os.getpid()}-{threading.get_ident()}{duoi}"


def _thay(tam, dich, lan=15, nghi=0.2):
    """os.replace có thử lại: trên Windows tệp đích đang được trả cho trình duyệt (đang mở đọc) thì replace bị từ chối tạm thời"""
    for i in range(lan):
        try:
            os.replace(tam, dich)
            return
        except PermissionError as ex:
            if i == lan - 1:
                raise RuntimeError(f"không thay được tệp xem trước {os.path.basename(dich)} — tệp đang bị chương trình khác mở ({ex})") from ex
            time.sleep(nghi)


def _ghi(dich, lam, nguon=None):
    """tạo `dich` nguyên tử: lam(tam) ghi ra tệp tạm → kiểm nguyên vẹn → os.replace. Có `nguon` và dich còn mới → trả luôn.
    Lỗi / quá hạn / bị ngắt → tệp đích cũ không bị đụng, tệp tạm bị xoá, ngoại lệ được ném tiếp (người gọi báo ra)."""
    with _khoa(dich):
        if nguon is not None and _moi(dich, nguon):
            return dich
        tam = _tam(dich)
        try:
            lam(tam)
            if not _nguyen_ven(tam):
                raise RuntimeError(f"tệp xem trước {os.path.basename(dich)} tạo ra bị rỗng hoặc cụt — không lưu")
            _thay(tam, dich)
        finally:
            if os.path.exists(tam):
                try:
                    os.remove(tam)
                except OSError:
                    pass                       # bị khoá tạm: _don_tam dọn ở lần chạy sau (tệp *~tam-* không bao giờ được dùng làm xem trước)
        return dich


def _mp3_xong(f, co):
    """mp3 do ffmpeg/libmp3lame ghi: khung Xing/Info đầu tệp chỉ được điền số khung KHI ffmpeg kết thúc êm.
    Bị giết giữa chừng → số khung = 0 → coi là cụt. Không có khung Xing/Info (mp3 nguồn khác) → không kết luận được, coi là xong."""
    dau = f.read(10)
    bo = 0
    if dau[:3] == b"ID3" and len(dau) == 10:
        bo = 10 + ((dau[6] & 0x7F) << 21 | (dau[7] & 0x7F) << 14 | (dau[8] & 0x7F) << 7 | (dau[9] & 0x7F))
    if bo >= co:
        return False                           # chỉ có thẻ ID3, chưa có khung âm nào
    f.seek(bo)
    b = f.read(200)
    for the in (b"Xing", b"Info"):
        i = b.find(the)
        if i >= 0 and len(b) >= i + 12:
            if struct.unpack(">I", b[i + 4:i + 8])[0] & 1:          # cờ "có số khung"
                return struct.unpack(">I", b[i + 8:i + 12])[0] > 0
            return True
    return True


def _mp4_xong(f, co):
    """mp4: các hộp cấp đỉnh phải nối khít tới cuối tệp và có moov + mdat (bị ngắt khi đang ghi / đang dời moov lên đầu → thiếu moov hoặc lệch cỡ)"""
    vt, co_moov, co_mdat = 0, False, False
    while vt < co:
        f.seek(vt)
        h = f.read(8)
        if len(h) < 8:
            return False
        n, loai = struct.unpack(">I", h[:4])[0], h[4:8]
        if n == 1:
            x = f.read(8)
            if len(x) < 8:
                return False
            n = struct.unpack(">Q", x)[0]
        elif n == 0:
            n = co - vt
        if n < 8:
            return False
        co_moov |= loai == b"moov"
        co_mdat |= loai == b"mdat"
        vt += n
    return vt == co and co_moov and co_mdat


def _nguyen_ven(p):
    """tệp xem trước đọc lại được trọn vẹn? (kiểm cấu trúc, rẻ: vài lần đọc ngắn, không giải mã)"""
    try:
        co = os.path.getsize(p)
        if co <= 0:
            return False
        duoi = os.path.splitext(p)[1].lower()
        with open(p, "rb") as f:
            if duoi == ".png":
                f.seek(max(0, co - 12))
                return b"IEND" in f.read()
            if duoi in (".jpg", ".jpeg"):
                f.seek(max(0, co - 32))
                return b"\xff\xd9" in f.read()
            if duoi == ".mp3":
                return _mp3_xong(f, co)
            if duoi == ".mp4":
                return _mp4_xong(f, co)
        return True
    except OSError:
        return False


def _moi(dich, nguon):
    """dich đã có, mới hơn nguồn và nguyên vẹn? (T4-13: tệp cụt — kể cả của bản cũ ghi thẳng — trả False để tạo lại)"""
    try:
        return os.path.getsize(dich) > 0 and os.path.getmtime(dich) >= os.path.getmtime(nguon) and _nguyen_ven(dich)
    except OSError:
        return False


def _ff():
    return chung.duong("ffmpeg")


def _esc(p):
    """escape đường dẫn cho tham số filter ffmpeg"""
    return p.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


# ----------------------------------------------------------------------------- font
def _font_png(muc, dich):
    import skia
    tf = skia.Typeface.MakeFromFile(muc["duong"])
    if tf is None:
        raise RuntimeError("skia không đọc được font")
    W, H = 900, 220
    surf = skia.Surface(W, H)
    c = surf.getCanvas()
    c.clear(skia.Color(*MAU_NEN))
    so_do = muc.get("so_do", {})
    ho = so_do.get("ho") or muc["ten"]
    kieu = so_do.get("kieu") or ""
    dong1 = ho if not kieu or kieu.lower() == "regular" else f"{ho} {kieu}"

    def ve(text, y, co, mau):
        font = skia.Font(tf, co)
        font.setSubpixel(True)
        w = font.measureText(text)
        if w > W - 60:
            co = max(18, co * (W - 60) / w)
            font = skia.Font(tf, co)
        paint = skia.Paint(AntiAlias=True, Color=mau)
        c.drawString(text, 30, y, font, paint)

    ve(dong1, 82, 58, skia.Color(255, 255, 255))
    ve(CAU_MAU, 172, 44, skia.Color(255, 220, 140))
    # nhãn nhỏ bằng font hệ thống
    tf2 = skia.Typeface("Segoe UI") or skia.Typeface.MakeDefault()
    f2 = skia.Font(tf2, 15)
    nhan = f"{muc['ten']}  ·  {so_do.get('dam', '')}" + ("  ·  nghiêng" if so_do.get("nghieng") else "") + ("  ·  variable" if so_do.get("var") else "")
    c.drawString(nhan, 30, 206, f2, skia.Paint(AntiAlias=True, Color=skia.Color(120, 125, 140)))
    img = surf.makeImageSnapshot()
    img.save(dich, skia.kPNG)
    return dich


# ----------------------------------------------------------------------------- lut
def mau_anh(chi_muc_dir=None):
    """ảnh mẫu 480×270 cho LUT: chụp giây 12 của clip mẫu (1 lần); không có clip → testsrc2 + gradient"""
    d = _thu_muc(chi_muc_dir)
    p = os.path.join(d, "_mau.jpg")
    if _nguyen_ven(p):
        return p

    def lam(t):
        loi = ""
        if os.path.isfile(clip_mau()):
            ma, _, err = chung.sh([_ff(), "-v", "error", "-y", "-ss", "12", "-i", clip_mau(), "-frames:v", "1",
                                   "-vf", "scale=480:-2,crop=480:270:0:'max(0,(ih-270)*0.28)'", "-q:v", "2", t], timeout=120)
            if ma == 0 and _nguyen_ven(t):
                return
            loi = f"clip mẫu lỗi (mã {ma}): {err.strip()[-120:]}; "
        ma, _, err = chung.sh([_ff(), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=480x270:rate=1", "-frames:v", "1", "-q:v", "2", t], timeout=60)
        if ma != 0:
            raise RuntimeError("không tạo được ảnh mẫu xem trước: " + loi + f"testsrc2 lỗi (mã {ma}): " + err.strip()[-200:])

    with _khoa(p):
        if _nguyen_ven(p):                     # luồng khác vừa tạo xong trong lúc chờ khoá
            return p
        return _ghi(p, lam)


def _lut_jpg(muc, dich, chi_muc_dir=None):
    mau = mau_anh(chi_muc_dir)
    fc = f"[0:v]split[a][b];[b]lut3d='{_esc(muc['duong'])}'[c];[a]crop=iw/2:ih:0:0[l];[c]crop=iw/2:ih:iw/2:0[r];[l][r]hstack"
    ma, _, err = chung.sh([_ff(), "-v", "error", "-y", "-i", mau, "-filter_complex", fc, "-q:v", "3", dich], timeout=120)
    if ma != 0 or not os.path.isfile(dich):
        raise RuntimeError(f"lut3d lỗi (mã {ma}): " + err.strip()[-200:])
    return dich


# ----------------------------------------------------------------------------- âm thanh
def _pcm(p, giay=None, sr=8000):
    cmd = [_ff(), "-v", "error"] + (["-t", str(giay)] if giay else []) + ["-i", p, "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"]
    e = dict(os.environ); e.setdefault("PYTHONUTF8", "1")
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=120, env=e, creationflags=chung._NO_WINDOW)
    except subprocess.TimeoutExpired as ex:     # subprocess.run đã giết ffmpeg; không vẽ sóng từ dữ liệu dở
        raise RuntimeError(f"đọc âm thanh để vẽ dạng sóng quá {ex.timeout:.0f} s: {os.path.basename(p)}") from ex
    except OSError as ex:
        raise RuntimeError(f"không chạy được ffmpeg để vẽ dạng sóng: {ex}") from ex
    if r.returncode != 0:                       # T4-13: tệp âm hỏng → stdout rỗng/dở; KHÔNG lưu thành sóng «im lặng»
        raise RuntimeError(f"ffmpeg đọc âm thanh lỗi (mã {r.returncode}): " + r.stderr.decode("utf-8", "replace").strip()[-200:])
    return r.stdout


def _song_png(muc, dich):
    import numpy as np
    from PIL import Image, ImageDraw
    pcm = _pcm(muc["duong"], 30 if muc["loai"] == "nhac" else None)
    x = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768.0
    W, H, COT = 600, 80, 200
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    if len(x) > 0:
        n = len(x) // COT or 1
        x = x[:n * COT] if len(x) >= COT else np.pad(x, (0, COT - len(x)))
        seg = x.reshape(COT, -1) if len(x) >= COT else x.reshape(COT, 1)
        mx = np.abs(seg).max(1)
        rms = np.sqrt((seg ** 2).mean(1))
        dinh = max(float(mx.max()), 1e-4)
        mx = mx / dinh; rms = rms / dinh
        bw = W / COT
        for i in range(COT):
            cx = i * bw
            h1 = max(1.5, mx[i] * (H / 2 - 2))
            h2 = max(1.0, rms[i] * (H / 2 - 2))
            dr.rectangle([cx + 0.5, H / 2 - h1, cx + bw - 1, H / 2 + h1], fill=MAU_SONG + (120,))
            dr.rectangle([cx + 0.5, H / 2 - h2, cx + bw - 1, H / 2 + h2], fill=MAU_SONG + (255,))
    else:
        dr.line([0, H / 2, W, H / 2], fill=MAU_SONG + (90,), width=1)   # chỉ khi ffmpeg mã 0 mà không có mẫu nào = âm thật sự rỗng
    im.save(dich, "PNG")
    return dich


def nghe(muc, chi_muc_dir=None):
    """file nghe thử (mp3 64k): nhạc 30 s đầu; sfx giữ nguyên nếu < 1 MB và là mp3/wav phát được, không thì chuyển mp3"""
    p = muc["duong"]
    duoi = os.path.splitext(p)[1].lower()
    if muc["loai"] == "sfx" and os.path.getsize(p) < 1_000_000 and duoi in (".mp3", ".wav", ".aac", ".m4a", ".ogg"):
        return p
    dich = os.path.join(_thu_muc(chi_muc_dir), muc["id"] + ".nghe.mp3")
    if _moi(dich, p):
        return dich

    def lam(t):
        cmd = [_ff(), "-v", "error", "-y", "-i", p] + (["-t", "30"] if muc["loai"] == "nhac" else []) + ["-vn", "-ac", "2", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "64k", t]
        ma, _, err = chung.sh(cmd, timeout=120)
        if ma != 0:
            raise RuntimeError(f"chuyển mp3 nghe thử lỗi (mã {ma}): " + err.strip()[-200:])

    return _ghi(dich, lam, nguon=p)


# ----------------------------------------------------------------------------- video / nền
def _khung_jpg(muc, dich):
    dur = float(muc.get("so_do", {}).get("dur") or 0)
    ss = "1" if dur >= 1.5 else "0"
    ma, _, err = chung.sh([_ff(), "-v", "error", "-y", "-ss", ss, "-i", muc["duong"], "-frames:v", "1", "-vf", "scale=480:-2", "-q:v", "4", dich], timeout=120)
    if ma != 0 or not os.path.isfile(dich):
        # video alpha / lạ: thử không -ss
        ma, _, err = chung.sh([_ff(), "-v", "error", "-y", "-i", muc["duong"], "-frames:v", "1", "-vf", "scale=480:-2,format=yuvj420p", "-q:v", "4", dich], timeout=120)
        if ma != 0 or not os.path.isfile(dich):
            raise RuntimeError(f"khung jpg lỗi (mã {ma}): " + err.strip()[-200:])
    return dich


def thu(muc, chi_muc_dir=None):
    """mp4 xem thử 480p, 4 s đầu, không tiếng (h264 nhanh)"""
    p = muc["duong"]
    dich = os.path.join(_thu_muc(chi_muc_dir), muc["id"] + ".thu.mp4")
    if _moi(dich, p):
        return dich
    sd = muc.get("so_do", {})
    w, h = int(sd.get("w") or 0), int(sd.get("h") or 0)
    scale = "scale=-2:480" if h > w else "scale=480:-2"
    vf = scale + ",format=yuv420p"

    def lam(t):
        ma, _, err = chung.sh([_ff(), "-v", "error", "-y", "-t", "4", "-i", p, "-an", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "27",
                               "-movflags", "+faststart", t], timeout=180)
        if ma != 0:
            raise RuntimeError(f"mp4 xem thử lỗi (mã {ma}): " + err.strip()[-200:])

    return _ghi(dich, lam, nguon=p)


# ----------------------------------------------------------------------------- ảnh
def _thumb(muc, dich, canh, giu_alpha):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    with Image.open(muc.get("bia") or muc["duong"]) as im:
        im.load()
        if giu_alpha and (im.mode in ("RGBA", "LA", "P")):
            im = im.convert("RGBA")
            im.thumbnail((canh, canh), Image.LANCZOS)
            im.save(dich, "PNG", optimize=True)
        else:
            im = im.convert("RGB")
            w, h = im.size
            if w > canh:
                im = im.resize((canh, max(1, round(h * canh / w))), Image.LANCZOS)
            im.save(dich, "JPEG", quality=82)
    return dich


# ----------------------------------------------------------------------------- điều phối
def tao(muc, ep=False, chi_muc_dir=None):
    """→ đường dẫn ảnh xem trước (tạo nếu chưa có / nguồn mới hơn) hoặc None nếu loại không có ảnh"""
    loai = muc.get("loai")
    nguon = muc.get("bia") or muc["duong"]
    d = _thu_muc(chi_muc_dir)
    mid = muc["id"]
    if loai == "font":
        dich = os.path.join(d, mid + ".png")
        return _ghi(dich, lambda t: _font_png(muc, t), nguon)
    if loai == "lut":
        dich = os.path.join(d, mid + ".jpg")
        return _ghi(dich, lambda t: _lut_jpg(muc, t, chi_muc_dir), nguon)
    if loai in ("nhac", "sfx"):
        dich = os.path.join(d, mid + ".png")
        _ghi(dich, lambda t: _song_png(muc, t), nguon)
        if ep:
            nghe(muc, chi_muc_dir)
        return dich
    if loai in ("nen", "video"):
        duoi = os.path.splitext(muc["duong"])[1].lower()
        if duoi in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif"):
            alpha = bool(muc.get("so_do", {}).get("alpha"))
            dich = os.path.join(d, mid + (".png" if alpha else ".jpg"))
            return _ghi(dich, lambda t: _thumb(muc, t, 480, alpha), nguon)
        dich = os.path.join(d, mid + ".jpg")
        _ghi(dich, lambda t: _khung_jpg(muc, t), nguon)
        if ep:
            thu(muc, chi_muc_dir)
        return dich
    if loai == "icon":
        dich = os.path.join(d, mid + ".png")
        return _ghi(dich, lambda t: _thumb(muc, t, 240, True), nguon)
    if loai in ("anh", "preset_capcut"):
        if loai == "preset_capcut" and not muc.get("bia"):
            return None
        alpha = bool(muc.get("so_do", {}).get("alpha"))
        dich = os.path.join(d, mid + (".png" if alpha else ".jpg"))
        return _ghi(dich, lambda t: _thumb(muc, t, 480, alpha), nguon)
    return None


if __name__ == "__main__":
    from kho import tim
    for mid in sys.argv[1:]:
        m = tim.lay(mid)
        print(mid, "→", tao(m, ep=True) if m else "không có")
