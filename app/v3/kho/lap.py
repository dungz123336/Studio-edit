# -*- coding: utf-8 -*-
"""Lập chỉ mục kho tài nguyên (CHỈ ĐỌC kho gốc) → bảng `muc` trong kho-chi-muc/kho.sqlite (kho/csdl.py; 1.2.21) + chi-muc.json.
UPSERT từng mục đổi / xoá mục mất — không ghi lại cả tệp (trước 1.2.21: danh-muc.jsonl).

NHIỀU GỐC (cac_goc()): goi_kem = app/tai-nguyen (bộ miễn phí đi kèm) · bo_mua = cau-hinh kho.bo_mua ·
  rieng = kho.duong_dan (nếu khác gói kèm) · them-xxxx = v3.kho_them[] (thư mục khách tự thêm).
  Mỗi mục có "goc"; "rel" tương đối với gốc đó. id ổn định: bo_mua băm rel (tương thích chỉ mục cũ), gốc khác băm "goc:rel".
  File trùng (tên + cỡ) giữa các gốc chỉ lập 1 lần (gốc đứng trước thắng).
  Trường "ai" (gắn nghĩa, kho/gan_nghia.py) được giữ/gắn lại từ bảng ai_nghia mỗi lần lập.
lap_tep(duong_ds, goc_khoa, goc_duong, chi_muc_dir=None) → [mục]  chỉ lập/đo các TỆP cho trước (font tải về…) và upsert — không quét cả kho.

lap(kho_goc=None, chi_muc_dir, tien_do=None, xem_truoc_nhanh=True, bo_qua_cache=False, huy=None) → thống kê dict
  (kho_goc=None → mọi gốc; chuỗi → 1 gốc kiểu bo_mua)
  - quét đệ quy, bỏ rác (.DS_Store, ._*, __MACOSX, .tmp/.bak/.zip/.rar/.url/.ini/.dat/.extra)
  - phân loại: nhac | sfx | font | lut | nen | icon | video | anh | preset_capcut | khac
  - đo: dur, w, h, lufs (nhạc 20 s đầu, ebur128), bpm (ước nhanh), peak (sfx), họ/đậm/nghiêng/variable/đủ dấu (font)
  - lập lại chỉ làm mục mới/đổi (so mtime + size); SO_LUONG (6) luồng đo tự quản cho ffmpeg/ffprobe
  - xem trước nhanh (font/lut/icon/nen/preset) sinh ngay; nhạc/sfx sinh lười khi UI hỏi (xem_truoc.py)
  1.2.23:
  - K-07: mục đo xong được ghi csdl THEO LÔ (LO_GHI mục / LO_GHI_GIAY giây) — bị giết / tắt máy giữa chừng thì lần sau làm tiếp phần còn lại.
  - K-18: bo_qua_cache=True (lập "ép") đo lại MỌI tệp nhưng KHÔNG xoá bảng trước: mục cũ ở nguyên tới khi bản đo mới ghi đè (cùng id).
  - T4-07: mỗi mục có hạn HAN_MUC_GIAY (kẹt → bỏ rơi luồng đó, bật luồng thay, giữ bản cũ, báo trong "qua_han"; ổ treo hẳn → dừng,
    mục còn lại vào "chua_do"); huy (threading.Event) dừng giữa chừng,
    giữ phần đã ghi, không xoá gì; tien_do được gọi đều cả lúc quét / lúc một tệp đo lâu (nhịp tim cho api).
  - T4-08 / K-09: gốc đã cấu hình mà KHÔNG truy cập được (ổ ngoài chưa cắm, ổ mạng rớt) → mục của gốc đó KHÔNG bị xoá vĩnh viễn: chuyển
    sang kho-chi-muc/goc-vang.json (AI không thấy tệp không mở được), cắm lại thì khôi phục ngay không đo lại; os.walk lỗi giữa chừng → giữ mục
    của phần không đọc được. Cảnh báo trả trong thống kê ("goc_vang", "canh_bao").
  - K-08: gợi ý thư mục cho âm thanh so theo TỪ NGUYÊN VẸN (không chuỗi con; bỏ từ chung "âm thanh"); gợi ý trái hẳn với độ dài thì độ dài quyết.
"""
import os, sys, re, json, time, wave, hashlib, threading, unicodedata
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung
from kho import dong_nghia, csdl

NFC = chung.NFC
SO_LUONG = 6
PHIEN_BAN = 3            # đổi khi thay cách tạo từ khoá/nhóm → mục cũ được dựng lại từ khoá (không đo lại)
BO_TEN = {".ds_store", "thumbs.db", "desktop.ini"}
BO_DUOI = {".ds_store", ".tmp", ".bak", ".zip", ".rar", ".7z", ".url", ".ini", ".dat", ".extra", ".lnk", ".db", ".exe", ".dll", ".part"}
BO_THU_MUC = {"__macosx", ".git", "node_modules", "ban-do-kho", "xem-truoc", "cache-anh"}
DUOI_AM = {".wav", ".mp3", ".aac", ".m4a", ".ogg", ".flac", ".aiff", ".aif", ".wma"}
DUOI_FONT = {".ttf", ".otf", ".ttc"}
DUOI_FONT_WEB = {".woff", ".woff2"}
DUOI_LUT = {".cube", ".3dl"}
DUOI_ANH = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif"}
DUOI_VIDEO = {".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v"}
DUOI_LIGHTROOM = {".xmp", ".lrtemplate", ".dng"}
DUOI_TAI_LIEU = {".pdf", ".txt", ".md", ".doc", ".docx", ".rtf"}
NHAC_DAI = 25.0           # giây: ≥ → nhạc (khi thư mục không nói rõ)
SFX_DAI_TOI_DA = 60.0     # K-08: thư mục nói "sfx" mà tệp dài hơn ngần này → là bản nhạc (độ dài quyết)
NHAC_NGAN_TOI_THIEU = 5.0  # K-08: thư mục nói "nhạc" mà tệp ngắn hơn ngần này → là tiếng hiệu ứng
LO_GHI = 200              # K-07: số mục đo xong thì ghi csdl một lần
LO_GHI_GIAY = 60          # K-07: hoặc quá ngần này giây kể từ lần ghi trước
HAN_MUC_GIAY = 300        # T4-07: một tệp đo quá ngần này (ổ mạng treo, tệp chỉ-trên-mây) → bỏ qua lần này, giữ bản cũ
NHIP_GIAY = 10            # T4-07: báo tiến độ ít nhất mỗi ngần này giây (api đo "dung_im_giay")
BO_ROI_TOI_DA = SO_LUONG  # T4-07: bỏ rơi quá ngần này luồng kẹt (ổ treo hẳn) → không bật luồng thay nữa, mục còn lại để lần sau
TEP_GOC_VANG = "goc-vang.json"   # T4-08/K-09: mục của gốc đang vắng mặt (giữ để cắm lại khỏi đo lại)
GOC_NGUOI_DUNG = ("bo_mua", "rieng")   # + "them-*": gốc khách cấu hình — vắng mặt thì GIỮ mục, không xoá
# K-08: từ khoá thư mục âm thanh, so theo TỪ nguyên vẹn (cụm nhiều từ = chuỗi từ liền nhau). Không có "am thanh" (= audio, từ chung).
TU_THU_MUC_AM = [("sfx", ["sound effect", "sound effects", "sfx", "sound fx", "soundfx", "hieu ung am", "hieu ung am thanh", "tieng dong"]),
                 ("nhac", ["nhac", "music", "bgm", "soundtrack", "soundtracks", "beat", "beats", "nhac nen"])]
TU_BO = {"utc", "the", "and", "of", "for", "version", "ver", "sec", "min", "cut", "mix", "full", "main", "mp3", "wav", "extra", "short",
         "reduced", "take", "vol", "pack", "update", "lan", "kho", "va", "ban", "quyen", "sound", "file", "copy", "new", "final", "v1", "v2"}
DAU_VIET = "ệởẳẫỡữđĐắộ"   # mã cần có trong cmap để coi là đủ dấu

_khoa = threading.Lock()


# ----------------------------------------------------------------------------- tiện ích
def _tokens(*phan):
    ra, seen = [], set()
    for s in phan:
        s = NFC(s or "")
        s = re.sub(r"\d{4}-\d{2}-\d{2}-\d{2}-\d{2}-\d{2}", " ", s)       # bỏ dấu thời gian trong tên gói
        for t in dong_nghia.tach(s):
            if t in TU_BO or (t.isdigit() and len(t) > 2):
                continue
            if t not in seen:
                seen.add(t); ra.append(t)
    return ra


def _hash4(s):
    return hashlib.sha1(NFC(s).encode("utf-8")).hexdigest()[:4]


def _co(duong_thu_muc, *tu):
    """thư mục (bỏ dấu) có chứa 1 trong các từ (bỏ dấu)?"""
    s = chung.khong_dau(duong_thu_muc)
    return any(chung.khong_dau(t) in s for t in tu)


def _tu(s):
    """chuỗi → danh sách từ (bỏ dấu, chữ thường, tách mọi ký tự không phải chữ/số)"""
    return [t for t in re.split(r"[^a-z0-9]+", chung.khong_dau(s)) if t]


def _co_tu(ten_thu_muc, *cum):
    """K-08: tên thư mục có chứa NGUYÊN một cụm từ (so theo từ, không theo chuỗi con: 'Heartbeat' ≠ 'beat')?"""
    tu = _tu(ten_thu_muc)
    for c in cum:
        ct = _tu(c)
        if ct and any(tu[i:i + len(ct)] == ct for i in range(len(tu) - len(ct) + 1)):
            return True
    return False


def _thu_muc_gan_nhat(rel_dir, bang):
    """xét từng cấp thư mục từ gần → xa; bang = [(nhãn, [cụm từ...]), ...]; trả nhãn đầu tiên khớp (theo từ nguyên vẹn) hoặc None"""
    phan = [p for p in re.split(r"[\\/]+", rel_dir) if p]
    for p in reversed(phan):
        for nhan, tu in bang:
            if _co_tu(p, *tu):
                return nhan
    return None


def _nhom(rel_dir):
    phan = [NFC(p) for p in re.split(r"[\\/]+", rel_dir) if p]
    phan = [p for p in phan if chung.khong_dau(p) not in ("mp3", "wav", "__macosx")]
    ra = []
    for p in reversed(phan[-3:]):
        ra.append(p)
    return ra[:2] if ra else []


def _la_goc_nguoi_dung(k):
    return k in GOC_NGUOI_DUNG or str(k).startswith("them-")


def cac_goc(vang=None):
    """→ [(khoá gốc, đường dẫn)] theo thứ tự ưu tiên khi trùng file. Đọc cau-hinh.json (kho.*, v3.kho_them).
    1.2.23 (K-09/T4-08): gốc KHÁCH cấu hình mà không truy cập được (ổ ngoài chưa cắm, ổ mạng rớt) không còn bị bỏ im lặng:
    truyền list `vang` để nhận [(khoá, đường)] các gốc đó (lap giữ mục của chúng, báo cảnh báo)."""
    g = chung.doc_json(os.path.join(chung.SKILL, "cau-hinh.json"), {}) or {}
    kho = g.get("kho") or {}
    v3 = g.get("v3") or {}
    ra = []

    def them(k, p):
        if not p or not isinstance(p, str):
            return
        p = os.path.abspath(os.path.expanduser(p))
        if not os.path.isdir(p):
            if vang is not None and _la_goc_nguoi_dung(k) and not any(os.path.normcase(p) == os.path.normcase(q) for _, q in vang):
                vang.append((k, p))
            return
        if any(os.path.normcase(p) == os.path.normcase(q) for _, q in ra):
            return
        ra.append((k, p))
    them("goi_kem", os.path.join(chung.SKILL, "tai-nguyen"))
    them("google", os.path.join(chung.duong("du_lieu"), "kho-them", "google-fonts"))      # font tải theo tên (kho/font_mang.py)
    them("bo_mua", kho.get("bo_mua"))
    them("rieng", kho.get("duong_dan"))
    for p in (v3.get("kho_them") or kho.get("them") or []):
        if isinstance(p, str) and p:
            them("them-" + _hash4(os.path.abspath(os.path.expanduser(p)).lower()), p)
    return ra


def _tao_id(loai, ten, rel, da_co, goc_khoa="bo_mua"):
    goc = f"{loai}.{chung.slug(ten, 40)}-{_hash4(rel if goc_khoa == 'bo_mua' else goc_khoa + ':' + rel)}"
    i, mid = 1, goc
    while mid in da_co:
        i += 1; mid = f"{goc}{i}"
    da_co.add(mid)
    return mid


def _ffprobe_video(p):
    ma, out, _ = chung.sh([chung.duong("ffprobe"), "-v", "error", "-print_format", "json", "-show_streams", "-show_format", p], timeout=60)
    if ma != 0:
        return None
    try:
        j = json.loads(out)
    except Exception:
        return None
    v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in j.get("streams", []) if s.get("codec_type") == "audio"), None)
    ra = {"dur": round(float(j.get("format", {}).get("duration") or 0), 2), "co_am": a is not None}
    if v:
        ra["w"], ra["h"] = int(v.get("width") or 0), int(v.get("height") or 0)
        rot = 0
        for sd in v.get("side_data_list", []) or []:
            if "rotation" in sd:
                rot = int(float(sd["rotation"]))
        if rot % 180 == 90:
            ra["w"], ra["h"] = ra["h"], ra["w"]
        pf = v.get("pix_fmt") or ""
        ra["alpha"] = bool(re.search(r"^(yuva|rgba|bgra|argb|abgr|gbrap|ya)", pf)) or v.get("codec_name") in ("prores", "qtrle", "png") and "a" in pf
        num, _, den = (v.get("r_frame_rate") or "30/1").partition("/")
        try:
            ra["fps"] = round(float(num) / float(den or 1), 2)
        except Exception:
            pass
    return ra


def _dur_am(p, duoi):
    if duoi == ".wav":
        try:
            with wave.open(p) as w:
                fr = w.getframerate()
                if fr:
                    return round(w.getnframes() / fr, 3)
        except Exception:
            pass
    info = chung.ffprobe(p)
    return round(float(info["dur"]), 3) if info else None


def _bpm(pcm, sr=11025, hop=256):
    """ước BPM bằng autocorrelation của đường bao onset (20 s, mono 11 kHz) → int hoặc None"""
    try:
        import numpy as np
        x = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768.0
        n = len(x) // hop
        if n < 200:
            return None
        env = np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(1))
        onset = np.maximum(np.diff(env), 0)
        onset = onset - onset.mean()
        if not np.any(onset):
            return None
        ac = np.correlate(onset, onset, "full")[len(onset) - 1:]
        fps = sr / hop
        lo, hi = int(fps * 60 / 200), int(fps * 60 / 60)
        if hi >= len(ac):
            return None
        seg = ac[lo:hi]
        if seg.max() <= 0:
            return None
        lag = lo + int(np.argmax(seg))
        bpm = 60.0 * fps / lag
        # chuẩn về 70..180 (gấp đôi/một nửa)
        while bpm < 70:
            bpm *= 2
        while bpm > 180:
            bpm /= 2
        return int(round(bpm))
    except Exception:
        return None


def _do_nhac(p):
    """20 s đầu: ebur128 (LUFS) + PCM mono 11 kHz (BPM) trong 1 lệnh"""
    ff = chung.duong("ffmpeg")
    ma, out, err = _sh_bytes([ff, "-v", "info", "-nostats", "-t", "20", "-i", p, "-af", "ebur128", "-ac", "1", "-ar", "11025", "-f", "s16le", "-"], 90)
    ra = {}
    m = re.search(r"I:\s+(-?[\d.]+|-inf)\s+LUFS", err[err.rfind("Summary:"):] if "Summary:" in err else err)
    if m and m.group(1) != "-inf":
        ra["lufs"] = round(float(m.group(1)), 1)
    if out:
        b = _bpm(out)
        if b:
            ra["bpm"] = b
    return ra


def _do_sfx(p):
    ff = chung.duong("ffmpeg")
    ma, _, err = chung.sh([ff, "-v", "info", "-nostats", "-i", p, "-af", "astats=measure_perchannel=none:measure_overall=Peak_level+RMS_level", "-f", "null", "-"], timeout=90)
    ra = {}
    m = re.search(r"Peak level dB:\s*(-?[\d.]+|-inf)", err)
    if m and m.group(1) != "-inf":
        ra["peak"] = round(float(m.group(1)), 1)
    m = re.search(r"RMS level dB:\s*(-?[\d.]+|-inf)", err)
    if m and m.group(1) != "-inf":
        ra["rms"] = round(float(m.group(1)), 1)
    return ra


def _sh_bytes(cmd, timeout):
    import subprocess
    e = dict(os.environ); e.setdefault("PYTHONUTF8", "1")
    try:
        r = subprocess.run([str(c) for c in cmd], capture_output=True, timeout=timeout, env=e, creationflags=chung._NO_WINDOW)
        return r.returncode, r.stdout, r.stderr.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return 124, b"", ""


def _doc_font(p):
    from fontTools.ttLib import TTFont
    import logging
    logging.getLogger("fontTools").setLevel(logging.ERROR)
    tt = TTFont(p, lazy=True, fontNumber=0)
    try:
        cmap = tt.getBestCmap() or {}
        du = all(ord(c) in cmap for c in DAU_VIET)
        os2 = tt["OS/2"] if "OS/2" in tt else None
        dam = int(os2.usWeightClass) if os2 else 400
        nghieng = bool(os2.fsSelection & 1) if os2 else False
        try:
            ho = NFC(tt["name"].getBestFamilyName() or "")
            kieu = NFC(tt["name"].getBestSubFamilyName() or "")
        except Exception:
            ho, kieu = "", ""
        if not nghieng and re.search(r"italic|oblique", kieu, re.I):
            nghieng = True
        var = "fvar" in tt
        truc = []
        if var:
            try:
                truc = [a.axisTag for a in tt["fvar"].axes]
            except Exception:
                pass
        so_glyph = len(cmap)
    finally:
        tt.close()
    return {"ho": ho.strip(), "kieu": kieu.strip(), "dam": dam, "nghieng": nghieng, "var": var, "truc": truc, "du_dau": du, "so_ky_tu": so_glyph}


def _doc_anh(p):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    with Image.open(p) as im:
        w, h = im.size
        alpha = im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info)
    return {"w": w, "h": h, "alpha": bool(alpha)}


# ----------------------------------------------------------------------------- quét
class LapBiHuy(Exception):
    """T4-07: người dùng bấm Huỷ lập chỉ mục (api /api/kho/lap?huy=1)"""


def _quet(kho_goc, goc="bo_mua", loi=None, nhip=None, huy=None):
    """→ danh sách ứng viên {"duong","rel","rel_dir","ten","duoi","size","mtime","loai","phu":{},"goc"}
    1.2.23 (T4-08): `loi` (list) nhận rel (dấu '/') của thư mục / tệp KHÔNG đọc được trong lúc quét ("" = cả gốc) — os.walk không còn
    nuốt lỗi im lặng; lap giữ mục cũ nằm dưới các chỗ đó thay vì coi là đã xoá. nhip(rel_dir) gọi định kỳ; huy.is_set() → LapBiHuy."""
    ra = []
    kho_goc = os.path.abspath(kho_goc)

    def _rel(p):
        try:
            r = os.path.relpath(p, kho_goc).replace("\\", "/")
        except ValueError:
            return ""
        return "" if r == "." else r

    def _loi_walk(e):
        if loi is not None:
            loi.append(_rel(getattr(e, "filename", None) or kho_goc))
    t_nhip = [time.time()]
    for root, ds, fs in os.walk(kho_goc, onerror=_loi_walk):
        if huy is not None and huy.is_set():
            raise LapBiHuy()
        if nhip and time.time() - t_nhip[0] >= 2:
            t_nhip[0] = time.time()
            try:
                nhip(_rel(root))
            except Exception:
                pass
        ds[:] = sorted(d for d in ds if chung.khong_dau(d) not in BO_THU_MUC and not d.startswith("._"))
        fs_set = set(fs)
        rel_dir = os.path.relpath(root, kho_goc)
        rel_dir = "" if rel_dir == "." else rel_dir
        # ---- dự án CapCut: thư mục gốc có draft_meta_info.json → chỉ đi vào subdraft
        if "draft_meta_info.json" in fs_set and "draft_content.json" in fs_set:
            ds[:] = [d for d in ds if d.lower() == "subdraft"]
            if not ds:   # không có subdraft: coi cả dự án là 1 preset
                _them_preset(ra, root, kho_goc, rel_dir, os.path.basename(root), fs_set)
            continue
        # ---- subdraft CapCut: 1 preset / thư mục
        if "sub_draft_config.json" in fs_set and "draft_content.json" in fs_set:
            ten = os.path.basename(root)
            try:
                cfg = chung.doc_json(os.path.join(root, "sub_draft_config.json"), {}) or {}
                ten = NFC(cfg.get("name") or ten)
            except Exception:
                pass
            _them_preset(ra, root, kho_goc, rel_dir, ten, fs_set)
            ds[:] = []
            continue
        for f in sorted(fs):
            if f.startswith("._") or f.lower() in BO_TEN:
                continue
            ten_goc, duoi = os.path.splitext(f)
            duoi = duoi.lower()
            if duoi in BO_DUOI or duoi == "":
                continue
            p = os.path.join(root, f)
            try:
                st = os.stat(p)
            except OSError:
                if loi is not None:                    # T4-08: tệp có tên mà không đọc được (ổ rớt giữa chừng) ≠ tệp đã xoá
                    loi.append(_rel(p))
                continue
            loai, phu = _phan_loai_so_bo(duoi, rel_dir, st.st_size)
            if not loai:
                continue
            ra.append({"duong": p, "rel": os.path.relpath(p, kho_goc), "rel_dir": rel_dir, "ten": NFC(ten_goc), "duoi": duoi,
                       "size": st.st_size, "mtime": int(st.st_mtime), "loai": loai, "phu": phu, "goc": goc})
    for x in ra:
        x.setdefault("goc", goc)
    return ra


def _them_preset(ra, root, kho_goc, rel_dir, ten, fs_set):
    p = os.path.join(root, "draft_content.json")
    try:
        st = os.stat(p)
    except OSError:
        return
    bia = os.path.join(root, "draft_cover.jpg") if "draft_cover.jpg" in fs_set else ""
    ra.append({"duong": p, "rel": os.path.relpath(p, kho_goc), "rel_dir": rel_dir, "ten": NFC(ten), "duoi": ".json",
               "size": st.st_size, "mtime": int(st.st_mtime), "loai": "preset_capcut", "phu": {"bia": bia, "nhom": ["capcut"]}})


def _phan_loai_so_bo(duoi, rel_dir, size):
    """phân loại theo đuôi + thư mục (chưa đo). Trả (loai|None, phụ)"""
    if duoi in DUOI_AM:
        nhan = _thu_muc_gan_nhat(rel_dir, TU_THU_MUC_AM)
        return "am", {"goi_y": nhan}
    if duoi in DUOI_FONT:
        return "font", {}
    if duoi in DUOI_FONT_WEB:
        return "khac", {"nhom": ["font_web"]}
    if duoi in DUOI_LUT:
        return "lut", {}
    if duoi in DUOI_ANH:
        return "anh", {}
    if duoi in DUOI_VIDEO:
        nen = _co(rel_dir, "background", "nen", "grid", "overlay", "texture", "hieu ung", "effect", "particle", "bokeh", "light leak", "filmburn", "film burn")
        return "video", {"nen": nen}
    if duoi == ".json":
        return "khac", {"nhom": ["tai_lieu"]}            # preset CapCut thật đi đường _them_preset (draft_content.json)
    if duoi in DUOI_LIGHTROOM:
        return "khac", {"nhom": ["lightroom"]}
    if duoi in DUOI_TAI_LIEU:
        return "khac", {"nhom": ["tai_lieu"]}
    return None, {}


# ----------------------------------------------------------------------------- đo từng mục
def _loai_am(goi_y, dur):
    """K-08: gợi ý thư mục ('sfx' | 'nhac' | None) + độ dài đo được → 'sfx' | 'nhac'. Gợi ý trái hẳn với độ dài thì độ dài quyết
    (bài 3 phút trong thư mục 'SFX' là nhạc; tiếng 1 s trong thư mục 'Music' là sfx). Không đo được độ dài → theo gợi ý."""
    if dur is None:
        return goi_y or "sfx"
    if goi_y == "sfx":
        return "nhac" if dur > SFX_DAI_TOI_DA else "sfx"
    if goi_y == "nhac":
        return "sfx" if dur < NHAC_NGAN_TOI_THIEU else "nhac"
    return "nhac" if dur >= NHAC_DAI else "sfx"


def _do(uv):
    """đo 1 ứng viên → (loai cuối, so_do dict). Chạy trong ThreadPool; mọi lỗi đều nuốt (ghi 'loi')."""
    loai, p, so_do = uv["loai"], uv["duong"], {}
    try:
        if loai == "am":
            dur = _dur_am(p, uv["duoi"])
            if dur is not None:
                so_do["dur"] = dur
            loai = _loai_am(uv["phu"].get("goi_y"), dur)
            if loai == "nhac":
                so_do.update(_do_nhac(p))
            else:
                so_do.update(_do_sfx(p))
        elif loai == "font":
            so_do.update(_doc_font(p))
        elif loai == "anh":
            so_do.update(_doc_anh(p))
            w, h = so_do["w"], so_do["h"]
            rel_dir = uv["rel_dir"]
            if _co(rel_dir, "icon", "character", "sticker", "emoji", "logo", "nhan vat"):
                loai = "icon"
            elif so_do["alpha"] and max(w, h) <= 1200:
                loai = "icon"
            elif _co(rel_dir, "background", "nen", "texture", "paper", "grid", "gradient", "overlay", "bokeh") or max(w, h) >= 1280:
                loai = "nen" if not so_do["alpha"] or max(w, h) >= 1280 else "icon"
            else:
                loai = "anh"
        elif loai == "video":
            info = _ffprobe_video(p)
            if info:
                so_do.update(info)
            loai = "nen" if uv["phu"].get("nen") else "video"
        elif loai == "lut":
            so_do["kich"] = _kich_lut(p)
        elif loai == "preset_capcut":
            so_do["kb"] = round(uv["size"] / 1024)
    except Exception as ex:
        so_do["loi"] = str(ex)[:120]
    return loai, so_do


def _kich_lut(p):
    try:
        with open(p, "r", encoding="utf-8", errors="replace") as f:
            for _ in range(40):
                d = f.readline()
                m = re.match(r"\s*LUT_3D_SIZE\s+(\d+)", d)
                if m:
                    return int(m.group(1))
    except Exception:
        pass
    return None


# ----------------------------------------------------------------------------- lập
def _js(m):
    return json.dumps(m, ensure_ascii=False, sort_keys=True)


def _p_goc_vang(chi_muc_dir):
    return os.path.join(chi_muc_dir, TEP_GOC_VANG)


def _doc_goc_vang(chi_muc_dir):
    """{khoá gốc: {"duong","luc","muc":[mục]}} — mục của gốc khách đang vắng mặt (T4-08/K-09)"""
    p = _p_goc_vang(chi_muc_dir)
    if not os.path.isfile(p):
        return {}
    d = chung.doc_json(p, None)
    if not isinstance(d, dict):
        chung.log(None, f"(lập chỉ mục: tệp {TEP_GOC_VANG} hỏng — mục của ổ vắng mặt sẽ được đo lại khi cắm ổ)")
        return {}
    return d


def _ghi_goc_vang(chi_muc_dir, d):
    p = _p_goc_vang(chi_muc_dir)
    if d:
        chung.ghi_json(p, d)
    elif os.path.isfile(p):
        os.remove(p)


def _bi_che(rel, ds_loi):
    """rel (dấu '/') nằm dưới — hoặc chính là — một chỗ không đọc được lúc quét ("" = cả gốc)"""
    rel = (rel or "").replace("\\", "/")
    return any(r == "" or rel == r or rel.startswith(r + "/") for r in ds_loi)


def lap(kho_goc=None, chi_muc_dir=None, tien_do=None, xem_truoc_nhanh=True, bo_qua_cache=False, huy=None):
    """quét kho gốc → bảng muc (upsert mục đổi, xoá mục mất) + chi-muc.json. tien_do(i, n, ten) được gọi từ nhiều luồng (đã khoá).
    Trả về thống kê: {"tong","theo_loai","giay","moi","giu","font_du_dau","luc", (1.2.23) "goc_vang","canh_bao","qua_han","giu_lai","chua_do"}
    1.2.23: ghi csdl theo lô (K-07) · bo_qua_cache đo lại mọi tệp mà không xoá bảng trước (K-18) · hạn từng mục + huy (T4-07) ·
    gốc vắng mặt / quét lỗi giữ mục thay vì xoá (T4-08, K-09). huy.is_set() → ghi phần đã đo rồi ném LapBiHuy (không xoá gì)."""
    t0 = time.time()
    vang = []
    mac_dinh = not ((isinstance(kho_goc, str) and kho_goc) or (isinstance(kho_goc, (list, tuple)) and kho_goc))
    if isinstance(kho_goc, str) and kho_goc:
        goc_ds = [("bo_mua", os.path.abspath(kho_goc))]
    elif isinstance(kho_goc, (list, tuple)) and kho_goc:
        goc_ds = list(kho_goc)
    else:
        goc_ds = cac_goc(vang=vang)
    if not mac_dinh:                                   # gốc chỉ định mà không có (ổ chưa cắm) → vắng mặt, không coi là rỗng
        con_ds = []
        for k, p in goc_ds:
            (con_ds if os.path.isdir(p) else vang).append((k, os.path.abspath(p)))
        goc_ds = con_ds
    chi_muc_dir = chi_muc_dir or chung.duong("kho_chi_muc")
    os.makedirs(chi_muc_dir, exist_ok=True)
    t_td = [time.time()]

    def _td(i, n, ten):
        t_td[0] = time.time()
        if tien_do:
            try:
                tien_do(i, n, ten)
            except Exception as ex:                    # tiến độ chỉ là hiển thị — hỏng thì ghi nhật ký, việc lập vẫn chạy
                chung.log(None, f"(lập chỉ mục: báo tiến độ lỗi {type(ex).__name__}: {ex})")

    def _kiem_huy():
        if huy is not None and huy.is_set():
            raise LapBiHuy()

    cu_ds = csdl.tat_ca(thu_muc=chi_muc_dir)
    cu_json = {m["id"]: _js(m) for m in cu_ds if m.get("id")}
    khoa_quet = {k for k, _ in goc_ds}
    khoa_vang = {k for k, _ in vang}
    canh_bao, goc_vang_tk = [], []

    # ---- T4-08 / K-09: gốc khách vắng mặt → mục của nó chuyển sang goc-vang.json (giữ để cắm lại khỏi đo lại; AI không thấy tệp không mở được)
    giu_vang = _doc_goc_vang(chi_muc_dir)
    if vang:
        for k, p in vang:
            giu = {m["id"]: m for m in ((giu_vang.get(k) or {}).get("muc") or []) if isinstance(m, dict) and m.get("id")}
            for m in cu_ds:
                if (m.get("goc") or "bo_mua") == k and m.get("id"):
                    giu[m["id"]] = m
            if giu:
                giu_vang[k] = {"duong": p, "luc": time.strftime("%Y-%m-%d %H:%M:%S"), "muc": list(giu.values())}
            goc_vang_tk.append({"khoa": k, "duong": p, "giu": len(giu)})
            canh_bao.append(f"Không thấy thư mục kho «{p}» (ổ ngoài chưa cắm / ổ mạng mất kết nối?) — giữ nguyên {len(giu)} mục của nó; "
                            "cắm lại rồi bấm Lập để dùng lại, không phải đo lại.")
        _ghi_goc_vang(chi_muc_dir, giu_vang)           # ghi TRƯỚC khi xoá dòng khỏi muc: hỏng giữa chừng vẫn không mất
        for c in canh_bao:
            _td(0, 0, c)

    # mục cũ để so: bảng muc + mục đang giữ của gốc vừa cắm lại (khôi phục không đo lại)
    cu = {}
    for k, v in giu_vang.items():
        if k in khoa_quet and isinstance(v, dict):
            for m in v.get("muc") or []:
                if isinstance(m, dict) and m.get("id") and m.get("rel"):
                    cu[(k, m["rel"])] = m
    cu.update({(m.get("goc") or "bo_mua", m.get("rel")): m for m in cu_ds})

    _td(0, 0, "đang quét thư mục…")
    uvs, da_thay, loi_quet = [], set(), {}
    for goc, duong_goc in goc_ds:
        _kiem_huy()
        ds_loi, moi = [], []
        for uv in _quet(duong_goc, goc, loi=ds_loi, nhip=lambda r, g=goc: _td(0, 0, f"đang quét: {r or g}…"), huy=huy):
            k = (os.path.basename(uv["duong"]).lower(), uv["size"])
            if k in da_thay and uv["loai"] != "preset_capcut":
                continue                                   # trùng file ở gốc đứng trước → bỏ
            moi.append(uv)
        uvs.extend(moi)
        da_thay.update((os.path.basename(uv["duong"]).lower(), uv["size"]) for uv in moi)
        if ds_loi:
            loi_quet[goc] = ds_loi
            canh_bao.append(f"Không đọc được {len(ds_loi)} thư mục/tệp trong «{duong_goc}» (vd «{ds_loi[0] or duong_goc}») — "
                            "giữ nguyên mục cũ ở đó, không xoá; kiểm tra ổ rồi bấm Lập lại.")
    n = len(uvs)
    ket_qua = [None] * n
    da_co_id = set()
    giu = 0
    viec = []
    for i, uv in enumerate(uvs):
        c = cu.get((uv["goc"], uv["rel"].replace("\\", "/")))
        if not bo_qua_cache and c and c.get("mtime") == uv["mtime"] and c.get("size") == uv["size"] and c.get("id") \
                and c["id"] not in da_co_id:
            if c.get("pb") != PHIEN_BAN:      # chỉ dựng lại từ khoá/nhóm, giữ số đo + xem trước
                m = _tao_muc(uv, c["loai"], c.get("so_do", {}), kho_goc)
                m["id"], m["xem_truoc"] = c["id"], c.get("xem_truoc", "")
                if c.get("ai"):
                    m["ai"] = c["ai"]
                c = m
            c["duong"] = uv["duong"]          # kho có thể đổi chỗ
            ket_qua[i] = c
            da_co_id.add(c["id"])
            giu += 1
        else:
            viec.append(i)
    # id cũ của tệp được đo lại (đổi nội dung / lập ép) được GIỮ khi loại không đổi → lịch sử dùng + nghĩa AI vẫn khớp
    du_tru = {}
    for i in viec:
        c = cu.get((uvs[i]["goc"], uvs[i]["rel"].replace("\\", "/")))
        if c and c.get("id") and c["id"] not in da_co_id and c["id"] not in du_tru.values():
            du_tru[i] = c["id"]
    da_co_id.update(du_tru.values())
    n_viec = len(viec)
    dem = [0]
    bat = {}                 # i → giờ bắt đầu đo (mục đang đo)
    bo_roi = set()           # i quá hạn → không nhận kết quả nữa
    xong_lo = []             # mục đo xong chưa ghi csdl
    dong = [False]
    da_ghi = {}              # id → json đã ghi trong lần lập này
    loi_do, qua_han = [], []
    ai_cache = csdl.ai_nghia_tat_ca(thu_muc=chi_muc_dir)
    goi_ai = _doc_ai_goi()

    def lam(i):
        if dong[0] or (huy is not None and huy.is_set()):
            return
        uv = uvs[i]
        with _khoa:
            bat[i] = time.time()
        try:
            loai, so_do = _do(uv)
            m = _tao_muc(uv, loai, so_do, kho_goc)
            with _khoa:
                cu_c = cu.get((uv["goc"], uv["rel"].replace("\\", "/")))
                if i in du_tru and (cu_c or {}).get("loai") == loai:
                    m["id"] = du_tru[i]
                else:
                    m["id"] = _tao_id(loai, m["ten"], uv["rel"].replace("\\", "/"), da_co_id, uv["goc"])
            if xem_truoc_nhanh and loai in ("font", "lut", "icon", "nen", "preset_capcut", "anh"):
                try:
                    from kho import xem_truoc
                    xt = xem_truoc.tao(m, ep=False, chi_muc_dir=chi_muc_dir)
                    if xt:
                        m["xem_truoc"] = os.path.relpath(xt, chi_muc_dir).replace("\\", "/")
                except Exception as ex:
                    m["so_do"]["loi_xt"] = str(ex)[:100]
        finally:
            with _khoa:
                bat.pop(i, None)
        with _khoa:
            if dong[0] or i in bo_roi:
                return
            ket_qua[i] = m
            xong_lo.append(m)
            dem[0] += 1
            k = dem[0]
        _td(k, n_viec, m["ten"])

    def ghi_lo():
        """K-07: ghi các mục đã đo xong (gắn nghĩa AI từ cache trước) — bị giết sau đó thì lần sau giữ được phần này"""
        with _khoa:
            lo = xong_lo[:]
            del xong_lo[:]
        if not lo:
            return
        _gan_ai_cache(lo, chi_muc_dir, cache=ai_cache, goi=goi_ai)
        doi = [m for m in lo if da_ghi.get(m["id"], cu_json.get(m["id"])) != _js(m)]
        if doi:
            try:
                csdl.upsert_muc(doi, thu_muc=chi_muc_dir)
            except Exception as ex:                    # csdl bận (việc khác đang ghi) → giữ lại, lần ghi sau thử tiếp
                chung.log(None, f"(lập chỉ mục: ghi lô {len(doi)} mục chưa được — {type(ex).__name__}: {ex}; sẽ ghi lại ở lô sau)")
                with _khoa:
                    xong_lo.extend(lo)
                return
            for m in doi:
                da_ghi[m["id"]] = _js(m)

    chua_do = []             # T4-07 (vòng 2): mục chưa được đo vì quá nhiều luồng kẹt (ổ đọc treo) → giữ bản cũ, lần sau đo tiếp
    if viec:
        # T4-07 (vòng 2): luồng TỰ QUẢN thay ThreadPoolExecutor. Một tệp đo quá HAN_MUC_GIAY thì luồng đang đo nó bị BỎ RƠI (lệnh đọc ổ mạng
        # không ngắt được) và một luồng mới được bật thay — trước đây luồng kẹt chiếm chỗ trong pool nên mục còn lại không bao giờ chạy.
        # Bỏ rơi quá BO_ROI_TOI_DA luồng (ổ treo hẳn) thì thôi bật thay: các luồng còn lại làm nốt hoặc cũng kẹt; hết luồng sống → dừng,
        # mục chưa đo vào `chua_do` (giữ bản cũ, báo rõ). Luồng là daemon: luồng kẹt không giữ tiến trình sống khi thoát.
        hang = list(reversed(viec))                  # pop() từ cuối = đúng thứ tự viec
        tho_i = {}                                   # luồng → mục đang đo (None = rảnh)
        tho_ds = []
        co_xong = threading.Event()
        so_bo_roi = [0]

        def tho_lam():
            th = threading.current_thread()
            while True:
                with _khoa:
                    if dong[0] or not hang or (huy is not None and huy.is_set()):
                        tho_i[th] = None
                        return
                    i = hang.pop()
                    tho_i[th] = i
                try:
                    lam(i)
                except Exception as e:               # một tệp lỗi không làm hỏng lần lập — ghi lại, báo trong cảnh báo
                    with _khoa:
                        loi_do.append(f"{uvs[i]['rel']}: {type(e).__name__}: {e}"[:200])
                with _khoa:
                    bi_bo = i in bo_roi
                    tho_i[th] = None
                co_xong.set()
                if bi_bo:                            # luồng đã bị thay thế khi kẹt → không lấy việc nữa
                    return

        def bat_tho():
            th = threading.Thread(target=tho_lam, daemon=True, name="kho-lap-do")
            with _khoa:
                tho_i[th] = None
                tho_ds.append(th)
            th.start()

        for _ in range(min(SO_LUONG, len(viec))):
            bat_tho()
        lan_ghi = time.time()
        try:
            while True:
                co_xong.wait(1.0)
                co_xong.clear()
                bay = time.time()
                with _khoa:
                    dang = {i: t for i, t in bat.items() if i not in bo_roi}      # mục đã bỏ rơi KHÔNG tính vào nhịp tim
                for i, t in sorted(dang.items(), key=lambda x: x[1]):            # T4-07: tệp đo quá hạn → bỏ qua lần này, giữ bản cũ
                    if bay - t <= HAN_MUC_GIAY:
                        continue
                    with _khoa:
                        bo_roi.add(i)
                        so_bo_roi[0] += 1
                        thay = so_bo_roi[0] <= BO_ROI_TOI_DA and bool(hang)
                    dang.pop(i, None)
                    qua_han.append(uvs[i]["rel"].replace("\\", "/"))
                    _td(dem[0], n_viec, f"bỏ qua «{uvs[i]['ten']}»: đo quá {HAN_MUC_GIAY} s (ổ chậm / tệp chưa tải về?)")
                    if thay:
                        bat_tho()
                if huy is not None and huy.is_set():
                    break
                if len(xong_lo) >= LO_GHI or (xong_lo and bay - lan_ghi >= LO_GHI_GIAY):
                    ghi_lo()
                    lan_ghi = time.time()
                with _khoa:
                    song = [th for th in tho_ds if th.is_alive() and tho_i.get(th) not in bo_roi]
                    con_hang = len(hang)
                if not song:                                 # mọi luồng đã xong hoặc đều kẹt
                    if con_hang:
                        with _khoa:
                            chua_do.extend(hang)
                            del hang[:]
                    break
                if dang and bay - t_td[0] >= NHIP_GIAY:      # nhịp tim: một tệp đo lâu (chưa quá hạn) vẫn báo đang làm gì
                    i0 = min(dang, key=dang.get)
                    _td(dem[0], n_viec, f"đang đo «{uvs[i0]['ten']}» ({int(bay - dang[i0])} s)")
        finally:
            with _khoa:
                dong[0] = True
    ghi_lo()                                           # lô cuối (kể cả khi huỷ: phần đã đo không mất)
    _kiem_huy()

    muc = [m for m in ket_qua if m]
    _gan_ai_cache(muc, chi_muc_dir, cache=ai_cache, goi=goi_ai)
    try:                                       # 1.2.19: tai của kho — đo ngân/chuỗi/độ phẳng/vân tay mel cho sfx+nhạc còn thiếu (rẻ, ~0,1 s/tệp)
        from kho import tai as _tai
        can_tai = [m for m in muc if m.get("loai") in ("sfx", "nhac")]
        for a in range(0, len(can_tai), LO_GHI):          # K-07: theo lô, mỗi lô ghi ngay
            _kiem_huy()
            lo = can_tai[a:a + LO_GHI]
            if _tai.do_thieu(lo, (lambda i, n_, ten, a=a: _td(a + i, len(can_tai), "đo tiếng: " + ten)) if tien_do else None, ghi=False):
                doi = [m for m in lo if da_ghi.get(m["id"], cu_json.get(m["id"])) != _js(m)]
                if doi:
                    csdl.upsert_muc(doi, thu_muc=chi_muc_dir)
                    for m in doi:
                        da_ghi[m["id"]] = _js(m)
    except LapBiHuy:
        raise
    except Exception as ex:
        chung.log(None, f"(đo tiếng thêm lỗi: {type(ex).__name__}: {ex})")
        canh_bao.append(f"Đo thêm tiếng (sfx/nhạc) lỗi: {type(ex).__name__}: {ex} — mục vẫn dùng được, lần lập sau đo tiếp.")
    _kiem_huy()
    muc.sort(key=lambda m: (m["loai"], chung.khong_dau(m["ten"])))
    con = {m["id"] for m in muc}
    # mục cũ KHÔNG được xoá: tệp chưa đo xong lần này (quá hạn / lỗi), nằm dưới chỗ quét lỗi, hoặc thuộc gốc không được quét (gọi chỉ định gốc)
    bao_ve = set()
    for i in viec:
        if ket_qua[i] is None:
            c = cu.get((uvs[i]["goc"], uvs[i]["rel"].replace("\\", "/")))
            if c and c.get("id"):
                bao_ve.add(c["id"])
    for m in cu_ds:
        k = m.get("goc") or "bo_mua"
        if (k in loi_quet and _bi_che(m.get("rel"), loi_quet[k])) or (not mac_dinh and k not in khoa_quet and k not in khoa_vang):
            bao_ve.add(m["id"])
    doi = [m for m in muc if da_ghi.get(m["id"], cu_json.get(m["id"])) != _js(m)]     # 1.2.21: chỉ upsert mục đổi
    mat = [i for i in cu_json if i not in con and i not in bao_ve]
    _ghi_csdl(doi, mat, chi_muc_dir)
    # gốc vừa quét xong → bỏ khỏi danh sách giữ; gốc không còn trong cấu hình → bỏ
    doi_giu = False
    for k in list(giu_vang):
        if k in khoa_quet or (mac_dinh and k not in khoa_vang):
            giu_vang.pop(k, None)
            doi_giu = True
    if doi_giu:
        _ghi_goc_vang(chi_muc_dir, giu_vang)
    if qua_han:
        canh_bao.append(f"{len(qua_han)} tệp đo quá {HAN_MUC_GIAY} s nên bỏ qua lần này (vd «{qua_han[0]}») — giữ bản cũ nếu có; "
                        "tệp trên ổ mạng / Google Drive cần tải về máy trước.")
    if chua_do:
        canh_bao.append(f"{len(chua_do)} tệp CHƯA đo lần này vì ổ đọc bị treo ({len(qua_han)} tệp đo quá {HAN_MUC_GIAY} s) — "
                        "giữ bản cũ nếu có; kiểm tra ổ mạng / Google Drive rồi bấm Lập để đo tiếp.")
    if loi_do:
        canh_bao.append(f"{len(loi_do)} tệp đo lỗi (vd {loi_do[0]}).")
    theo_loai = {}
    for m in muc:
        theo_loai[m["loai"]] = theo_loai.get(m["loai"], 0) + 1
    tk = {"tong": len(muc), "theo_loai": dict(sorted(theo_loai.items())), "giay": round(time.time() - t0, 1), "moi": len(viec), "giu": giu,
          "upsert": len(doi), "xoa": len(mat), "giu_lai": len(bao_ve),
          "font_du_dau": sum(1 for m in muc if m["loai"] == "font" and m["so_do"].get("du_dau")),
          "luc": time.strftime("%Y-%m-%d %H:%M:%S"), "kho_goc": "; ".join(p for _, p in goc_ds),
          "goc": [{"khoa": k, "duong": p, "so": sum(1 for m in muc if m.get("goc", "bo_mua") == k)} for k, p in goc_ds]
                 + [{"khoa": g["khoa"], "duong": g["duong"], "so": 0, "vang": True, "giu": g["giu"]} for g in goc_vang_tk],
          "co_ai": sum(1 for m in muc if m.get("ai")),
          "goc_vang": goc_vang_tk, "canh_bao": canh_bao, "qua_han": qua_han[:20], "loi_do": loi_do[:20],
          "chua_do": len(chua_do)}
    chung.ghi_json(os.path.join(chi_muc_dir, "chi-muc.json"), tk)
    _td(len(viec), len(viec), "xong")
    return tk


def _ghi_csdl(doi, mat, chi_muc_dir):
    """upsert mục đổi + xoá mục mất trong 1 giao dịch"""
    from contextlib import closing
    with closing(csdl.mo(chi_muc_dir)) as c:
        with c:
            if doi:
                csdl.upsert_muc(doi, c=c)
            if mat:
                csdl.xoa_muc(mat, c=c)


def lap_tep(duong_ds, goc_khoa, goc_duong, chi_muc_dir=None, xem_truoc_nhanh=False):
    """1.2.21: lập chỉ mục CHỈ các tệp cho trước (đã nằm trong gốc `goc_duong`, khoá `goc_khoa` — vd font Google vừa tải)
    → đo, tạo mục, gắn nghĩa cache, upsert. Tệp đã có trong csdl (cùng mtime+size) → giữ. Trả [mục]."""
    chi_muc_dir = chi_muc_dir or chung.duong("kho_chi_muc")
    goc_duong = os.path.abspath(goc_duong)
    da_co = {(m.get("goc") or "bo_mua", m.get("rel")): m for m in csdl.tat_ca(thu_muc=chi_muc_dir)}
    da_co_id = {m["id"] for m in da_co.values()}
    ra, moi = [], []
    for p in duong_ds:
        p = os.path.abspath(p)
        try:
            st = os.stat(p)
        except OSError:
            continue
        rel = os.path.relpath(p, goc_duong)
        rel_dir = os.path.dirname(rel)
        ten_goc, duoi = os.path.splitext(os.path.basename(p))
        loai, phu = _phan_loai_so_bo(duoi.lower(), rel_dir, st.st_size)
        if not loai:
            continue
        c = da_co.get((goc_khoa, rel.replace("\\", "/")))
        if c and c.get("mtime") == int(st.st_mtime) and c.get("size") == st.st_size:
            ra.append(c)
            continue
        uv = {"duong": p, "rel": rel, "rel_dir": rel_dir, "ten": NFC(ten_goc), "duoi": duoi.lower(), "size": st.st_size,
              "mtime": int(st.st_mtime), "loai": loai, "phu": phu, "goc": goc_khoa}
        loai2, so_do = _do(uv)
        m = _tao_muc(uv, loai2, so_do, None)
        m["id"] = c["id"] if c else _tao_id(loai2, m["ten"], rel.replace("\\", "/"), da_co_id, goc_khoa)
        if c and c.get("ai"):
            m["ai"] = c["ai"]
        if xem_truoc_nhanh and loai2 in ("font", "lut", "icon", "nen", "preset_capcut", "anh"):
            try:
                from kho import xem_truoc
                xt = xem_truoc.tao(m, ep=False, chi_muc_dir=chi_muc_dir)
                if xt:
                    m["xem_truoc"] = os.path.relpath(xt, chi_muc_dir).replace("\\", "/")
            except Exception as ex:
                m["so_do"]["loi_xt"] = str(ex)[:100]
        moi.append(m); ra.append(m)
    if moi:
        _gan_ai_cache(moi, chi_muc_dir)
        try:
            from kho import tai as _tai
            _tai.do_thieu(moi, ghi=False)
        except Exception:
            pass
        csdl.upsert_muc(moi, thu_muc=chi_muc_dir)
    return ra


def _tao_muc(uv, loai, so_do, kho_goc):
    nhom = uv["phu"].get("nhom") or _nhom(uv["rel_dir"])
    phan_tm = [p for p in re.split(r"[\\/]+", uv["rel_dir"]) if p][-3:]
    tu_khoa = _tokens(uv["ten"], *phan_tm)
    if loai == "font":
        tu_khoa = _tokens(uv["ten"], so_do.get("ho", ""), so_do.get("kieu", ""))
        if so_do.get("du_dau"):
            tu_khoa.append("viet")
        tu_khoa.append("font")
    tu_khoa = dong_nghia.mo_rong(tu_khoa)
    nhom_kd = [chung.khong_dau(x) for x in nhom]
    for t in nhom_kd:
        for tk in dong_nghia.tach(t):
            if tk not in tu_khoa and tk not in TU_BO:
                tu_khoa.append(tk)
    m = {"id": "", "loai": loai, "ten": uv["ten"], "duong": uv["duong"], "rel": uv["rel"].replace("\\", "/"), "goc": uv.get("goc", "bo_mua"),
         "nhom": nhom, "tu_khoa": tu_khoa[:60], "so_do": so_do, "xem_truoc": "", "mtime": uv["mtime"], "size": uv["size"], "pb": PHIEN_BAN}
    if loai == "font":
        m["du_dau"] = bool(so_do.get("du_dau"))
    if uv["phu"].get("bia"):
        m["bia"] = uv["phu"]["bia"]
    return m


def dau_muc(m):
    """dấu vân tay nội dung (file đổi → gắn nghĩa lại)"""
    return f"{m.get('size')}-{m.get('mtime')}"


def dau_goi(m):
    """dấu vân tay cho bộ đi kèm gói (tai-nguyen/): cỡ + tên — mtime đổi khi giải nén ở máy khách nên không dùng được"""
    return f"{m.get('size')}-{chung.khong_dau(m.get('ten') or '')}"


def _doc_ai_goi():
    return chung.doc_json(os.path.join(chung.SKILL, "tai-nguyen", "ai-nghia.json"), {}) or {}


def _gan_ai_cache(muc, chi_muc_dir, cache=None, goi=None):
    """gắn lại trường ai + số đo âm thêm từ cache gan_nghia (bảng ai_nghia) cho mục còn đúng dấu vân tay.
    1.2.19: thêm nguồn tai-nguyen/ai-nghia.json đi kèm gói (nghĩa đã gắn ở máy người bán cho bộ miễn phí) — khớp theo cỡ+tên.
    1.2.23 (K-07): cache / goi truyền sẵn được (lap gọi theo lô — không đọc lại cả bảng ai_nghia mỗi lô)."""
    if cache is None:
        cache = csdl.ai_nghia_tat_ca(thu_muc=chi_muc_dir)
    if goi is None:
        goi = _doc_ai_goi()
    goi_theo_dau = {v.get("dau2"): v for v in goi.values() if isinstance(v, dict) and v.get("dau2")} if goi else {}
    for m in muc:
        c = cache.get(m.get("id"))
        if not c or c.get("dau") != dau_muc(m):
            c = goi_theo_dau.get(dau_goi(m)) if (goi_theo_dau and m.get("goc") == "goi_kem") else None
        if not c:
            continue
        if c.get("ai"):
            m["ai"] = c["ai"]
        if c.get("do"):
            m.setdefault("so_do", {}).update(c["do"])


if __name__ == "__main__":
    def _td(i, n, ten):
        if n and (i % 50 == 0 or i == n):
            print(f"  {i}/{n} {ten}", flush=True)
    _tk = lap(tien_do=_td, bo_qua_cache="--ep" in sys.argv)
    for _c in _tk.get("canh_bao") or []:
        print("CẢNH BÁO: " + _c, file=sys.stderr, flush=True)
    print(json.dumps(_tk, ensure_ascii=False, indent=1), flush=True)
    if _tk.get("qua_han"):          # T4-07: luồng đo tệp quá hạn có thể còn kẹt trong lệnh đọc ổ mạng — không để nó giữ tiến trình sống
        sys.stderr.flush()
        os._exit(0)
