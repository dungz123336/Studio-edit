# -*- coding: utf-8 -*-
"""Tách người (MODNet ONNX, DirectML|CPU) → rãnh alpha xám alpha-<hash>.mp4 (cạnh ngắn 720) và tach_anh() cho 1 khung.
Chất lượng: letterbox bội 32, alpha mềm (không ngưỡng cứng, không lọc mảng rời), nhất quán thời gian bằng
optical flow Farneback (256 px) + trộn theo độ tin cậy, guided filter (boxFilter, r=4 @720) bám mép ảnh thật.
1.2.21 (B3): KHÔNG TREO khi GPU hỏng — mọi lời gọi ORT (mở phiên, suy luận) chạy trong luồng có hạn (GPU 20 s / CPU 60 s mỗi khung,
cau_hinh alpha_khung_toi_da_giay / alpha_khung_cpu_toi_da_giay); GPU lỗi/quá hạn → _GPU_HONG cho phiên + nhớ phan-cung.json ort_loi
(tới khi "Đo lại"), rơi về CPU; CPU quá hạn → RuntimeError "tách người treo". tao_ranh đo tốc độ thật 30 khung đầu: GPU chậm > 5×
nang_luc → chuyển CPU nếu CPU nhanh hơn."""
import os, sys, time, threading, queue, ctypes
import numpy as np
import cv2
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung

PHIEN_BAN = 3          # đổi khi thuật toán đổi → cache mới
_SESS = {}             # provider → session
_KHOA = threading.Lock()
_CPU = "CPUExecutionProvider"
_GPU_HONG = False      # 1.2.21 (B3): provider GPU (DML/CUDA/CoreML) đã ném lỗi hoặc không trả về trong hạn ở PHIÊN này → mọi lời gọi sau dùng CPU
_GPU_HONG_LY_DO = ""


# ---------------------------------------------------------------- 1.2.23 (T3-01): lỗi GỐC có phân loại — tiến trình con báo cha bằng dòng @@LOI
O_TOI_THIEU_GB = 0.3       # kỹ thuật: dưới mức này ffmpeg ghi rãnh gần như chắc chắn hỏng giữa chừng → báo ổ đầy ngay
LOAI_KHONG_THU_LAI = ("o_day", "cpu_cham", "proxy")     # thử provider khác cũng hỏng y hệt → báo thẳng khách, không mất thêm 5 phút


class LoiAlpha(RuntimeError):
    """lỗi tách người đã phân loại: loai ∈ o_day | cpu_cham | proxy | ghi | khac; str() = câu tiếng Việt cho khách/AI"""

    def __init__(self, loai, thong_bao):
        super().__init__(thong_bao)
        self.loai = loai


def _phan_loai(ex, cache, provider=None, err_ghi=""):
    """ngoại lệ bất kỳ (+ đuôi stderr ffmpeg ghi) → LoiAlpha có câu rõ nguyên nhân (ổ đầy / CPU quá chậm / proxy hỏng / ghi lỗi)"""
    if isinstance(ex, LoiAlpha):
        return ex
    s = f"{type(ex).__name__}: {ex}" if str(ex) else type(ex).__name__
    tr = chung.o_dia_trong_gb(cache)
    het_cho = (getattr(ex, "errno", None) == 28 or "No space left" in err_ghi or "not enough space" in err_ghi.lower()
               or "No space left" in s or (tr is not None and tr < O_TOI_THIEU_GB))
    if het_cho:
        o = os.path.splitdrive(os.path.abspath(cache))[0] or os.path.abspath(cache)
        con = f"{tr * 1024:.0f} MB" if tr is not None else "không đo được dung lượng"
        return LoiAlpha("o_day", f"tách người: ổ {o} còn {con} trống — không ghi được rãnh tách người. Giải phóng ổ đĩa (≥ 1 GB) rồi chạy lại.")
    if "tách người treo" in s:                       # chỉ ném khi CPU (GPU quá hạn thì đã tự rơi về CPU)
        han = _han_khung(_CPU)
        return LoiAlpha("cpu_cham", f"tách người: CPU quá chậm — một lượt MODNet trên CPU vượt {han:.0f} s (máy đang quá tải hoặc quá yếu). "
                                     f"Đóng bớt ứng dụng nặng rồi chạy lại, hoặc bỏ hiệu ứng cần tách người. ({s[-160:]})")
    if "không đọc được proxy" in s:
        return LoiAlpha("proxy", f"tách người: không đọc được video proxy ({s[-160:]}) — chạy lại bước đọc (proxy có thể đã bị xoá/hỏng).")
    if err_ghi.strip():
        return LoiAlpha("ghi", f"tách người: ffmpeg ghi rãnh lỗi — {err_ghi.strip()[-200:]} ({s[-120:]})")
    return LoiAlpha("khac", f"tách người lỗi: {s[-240:]}")


def _popen_ghi_loi(cmd, stdin=None, stdout=None, uu_tien_thap=False, err_path=None):
    """như chung.popen nhưng stderr ghi ra tệp err_path (để biết lỗi gốc của ffmpeg: ổ đầy, codec…) thay vì DEVNULL"""
    import subprocess
    e = dict(os.environ); e.setdefault("PYTHONUTF8", "1")
    flags = getattr(chung, "_NO_WINDOW", 0) | (0x00004000 if (uu_tien_thap and os.name == "nt") else 0)
    err = open(err_path, "wb") if err_path else subprocess.DEVNULL
    try:
        return subprocess.Popen([str(c) for c in cmd], stdin=stdin, stdout=stdout, stderr=err, creationflags=flags, env=e)
    finally:
        if err_path:
            err.close()                                           # con giữ bản sao handle


def _im_toi_da_doc():
    """T3-04: giây 'ffmpeg đọc proxy không nhả khung mới' coi là treo — cùng nguồn với chung.chay_ffmpeg / doc.broll / doc.ong_khung
    (env STUDIO_FFMPEG_IM_TOI_DA → cau-hinh ffmpeg_im_toi_da_giay → 300, ≥ 30). Thời gian suy luận (luồng đọc chờ hàng) KHÔNG tính."""
    try:
        try:
            from doc.ong_khung import im_toi_da
        except ImportError:
            from ong_khung import im_toi_da
        return im_toi_da()
    except Exception:
        return 300.0


def _duoi_tep(p, n=600):
    try:
        with open(p, "rb") as f:
            f.seek(0, 2); f.seek(max(0, f.tell() - n))
            return f.read().decode("utf-8", "replace")
    except OSError:
        return ""


def _cho_tien_trinh(p, han):
    """chờ tiến trình tối đa `han` giây, quá hạn → kill (không đứng im vô hạn) → returncode"""
    import subprocess
    try:
        return p.wait(timeout=han)
    except subprocess.TimeoutExpired:
        try:
            p.kill()
        except Exception:
            pass
        try:
            return p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            return None


# ---------------------------------------------------------------- hạn giờ (1.2.21 B3) — không còn lời gọi ORT nào được đứng im vô hạn
def _la_gpu(pv):
    return bool(pv) and pv != _CPU


def _han_khung(provider):
    """hạn một lần suy luận (giây): GPU alpha_khung_toi_da_giay (20) · CPU alpha_khung_cpu_toi_da_giay (60, lớn hơn vì CPU chậm thật)"""
    cfg = chung.cau_hinh() or {}
    if _la_gpu(provider):
        return max(1.0, float(cfg.get("alpha_khung_toi_da_giay", 20) or 20))
    return max(1.0, float(cfg.get("alpha_khung_cpu_toi_da_giay", 60) or 60))


def _han_mo_phien(provider):
    """hạn mở phiên ORT (giây): mở DML trên card đã chết cũng có thể treo"""
    cfg = chung.cau_hinh() or {}
    return max(5.0, float(cfg.get("alpha_mo_phien_toi_da_giay", 30 if _la_gpu(provider) else 90) or 30))


def _chay_co_han(fn, han, ten):
    """chạy fn() trong luồng daemon, chờ tối đa `han` giây → kết quả. Quá hạn → TimeoutError (luồng kẹt bị bỏ lại — ORT không huỷ
    được lệnh đang chạy trên card — nhưng luồng gọi KHÔNG đứng im); fn ném lỗi → ném lại ở luồng gọi."""
    kq = {}

    def _w():
        try:
            kq["r"] = fn()
        except BaseException as ex:      # noqa — mọi lỗi (kể cả lỗi C++ ORT bọc thành RuntimeError) chuyển về luồng gọi
            kq["e"] = ex
    t = threading.Thread(target=_w, daemon=True, name=ten)
    t.start()
    t.join(han)
    if t.is_alive():
        raise TimeoutError(f"{ten} không trả về sau {han:.0f} s (treo)")
    if "e" in kq:
        raise kq["e"]
    return kq["r"]


def _danh_dau_gpu_hong(du_an, provider, loi):
    """provider GPU lỗi/treo → (1) _GPU_HONG cho PHIÊN (tiến trình) này: _session/provider_mac_dinh trả CPU; (2) bỏ phiên GPU đã mở;
    (3) ghi nhat-ky.txt; (4) nhớ phan-cung.json["ort_loi"][provider] (CÓ HẠN 1–24 h — F-07) + ort_loi_luc → lần chạy sau dùng CPU tới khi hết hạn hoặc khách bấm
    "Đo lại" (phan_cung(lam_moi=True) ghi "luc" mới hơn lỗi → provider_mac_dinh thử card lại)."""
    global _GPU_HONG, _GPU_HONG_LY_DO
    if not _la_gpu(provider):
        return
    ly_do = str(loi)[-240:]
    moi = not _GPU_HONG
    _GPU_HONG, _GPU_HONG_LY_DO = True, ly_do
    with _KHOA:
        _SESS.pop(provider, None)
    if moi:
        chung.log(du_an, f"alpha: {provider} HỎNG ({ly_do}) → tách người bằng CPU cho hết phiên; đã nhớ vào phan-cung.json có thời hạn (tự thử card lại sau 1–24 giờ, hoặc bấm Đo lại máy)")
    try:
        chung.nho_loi_phan_cung("ort_loi", provider, ly_do)
        luc = time.strftime("%Y-%m-%d %H:%M:%S")

        def _f(d):
            d.setdefault("ort_loi_luc", {})[provider] = {"luc": luc, "loi": ly_do[-200:]}
        chung.cap_nhat_phan_cung(_f)
    except Exception:
        pass


def _ort_loi_con_hieu_luc(pc, pv):
    """phan-cung.json ghi pv từng hỏng, lỗi CÒN HẠN (chung.loi_con_hieu_luc: 1 h × 2^(lần−1), ≤ 24 h — 1.2.23 F-07: trước đây không có
    hạn, một lần card quá 20 s là tách người chạy CPU mãi) và chưa "Đo lại" từ đó (pc["luc"] — giờ đo phần cứng — không mới hơn giờ lỗi).
    Áp cho mọi provider GPU: DirectML, CUDA, CoreML (Mac)."""
    if not _la_gpu(pv) or not (pc.get("ort_loi") or {}).get(pv):
        return False
    if not chung.loi_con_hieu_luc(pc, "ort_loi", pv):
        return False                                      # hết hạn → thử card lại (lỗi tiếp → lần+1, hạn gấp đôi)
    luc_loi = ((pc.get("ort_loi_luc") or {}).get(pv) or {}).get("luc") or ""
    luc_do = str(pc.get("luc") or "")
    return not (luc_loi and luc_do and luc_do > luc_loi)


# ---------------------------------------------------------------- phiên ONNX
def provider_mac_dinh():
    """Windows: DirectML (theo phan_cung) · Mac: CoreML nếu onnxruntime có (Neural Engine/GPU) · còn lại CPU.
    1.2.21 (B3): card đã hỏng trong phiên (_GPU_HONG) hoặc phan-cung.json ghi ort_loi còn hạn, chưa "Đo lại" → CPU.
    1.2.23: khách chọn "chỉ CPU" (STUDIO_CPU_ONLY / tang_toc=cpu) → CPU cả trên Mac (trước: Mac vẫn bật CoreML)."""
    pc = chung.phan_cung()
    pv = pc.get("ort", _CPU)
    if chung.chi_cpu():
        return _CPU
    if sys.platform == "darwin":
        try:
            import onnxruntime as ort
            if "CoreMLExecutionProvider" in ort.get_available_providers():
                pv = "CoreMLExecutionProvider"
            else:
                pv = _CPU
        except Exception:
            pv = _CPU
    if _GPU_HONG or _ort_loi_con_hieu_luc(pc, pv):
        return _CPU
    return pv


def _session(provider=None):
    """session MODNet theo provider ("DmlExecutionProvider"|"CoreMLExecutionProvider"|"CPUExecutionProvider"); dùng lại nếu đã mở.
    1.2.21 (B3): mở phiên trong luồng có hạn (_han_mo_phien); GPU lỗi/treo → _danh_dau_gpu_hong → phiên CPU. Không giữ _KHOA lúc mở
    (mở DML trên card chết có thể treo — không được khoá cả mô-đun)."""
    import onnxruntime as ort
    pc = chung.phan_cung()
    if provider is None:
        provider = provider_mac_dinh()
    if provider not in ort.get_available_providers():
        provider = _CPU
    if (_GPU_HONG or chung.chi_cpu()) and _la_gpu(provider):      # 1.2.23: "chỉ CPU" thắng cả provider GPU truyền thẳng vào
        provider = _CPU
    with _KHOA:
        s = _SESS.get(provider)
    if s is not None:
        return s, provider
    so = ort.SessionOptions()
    so.log_severity_level = 3
    if provider == "DmlExecutionProvider":
        so.enable_mem_pattern = False
        so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    else:
        so.intra_op_num_threads = max(2, int(pc.get("luong", 8)) - 2)
        # 1.2.24 (B4): luồng ORT mặc định QUAY CHỜ (spin) — máy bận (vẽ chữ, x264 nền chạy cùng lúc) thì các luồng quay giành CPU của nhau:
        # đo 18/11 trên máy 16 luồng, x264 chạy kèm: 889 → 413 ms/khung khi tắt quay chờ; máy rảnh không đổi (293 → 283 ms)
        try:
            so.add_session_config_entry("session.intra_op.allow_spinning", "0")
        except Exception:
            pass
    md = os.path.join(chung.duong("mo_hinh"), "modnet.onnx")
    # CoreML không đỡ hết toán tử → kèm CPU để ORT tự chia đồ thị; DML/CPU giữ một provider như cũ
    pvs = [provider, _CPU] if provider == "CoreMLExecutionProvider" else [provider]
    try:
        s = _chay_co_han(lambda: ort.InferenceSession(md, so, providers=pvs), _han_mo_phien(provider), f"mở phiên MODNet {provider}")
    except Exception as ex:
        if provider != _CPU:
            _danh_dau_gpu_hong(None, provider, ex)
            # R5 (1.2.21): gọi lại _session("CPU") NGOÀI _KHOA — Lock không tái nhập, gọi đệ quy bên trong = tự khoá chết
            return _session(_CPU)
        if isinstance(ex, TimeoutError):
            raise RuntimeError(f"tách người treo: {ex}")
        raise
    with _KHOA:
        s = _SESS.setdefault(provider, s)     # luồng khác vừa mở xong trước → dùng bản đó
    return s, provider


def _kich_thuoc_mang(w, h, ref):
    """cạnh ngắn → ref, cạnh dài theo tỉ lệ; trả (rw, rh) trước đệm và (pw, ph) bội 32 sau đệm"""
    if w <= h:
        rw, rh = ref, int(round(h * ref / w))
    else:
        rh, rw = ref, int(round(w * ref / h))
    pw, ph = (rw + 31) // 32 * 32, (rh + 31) // 32 * 32
    return rw, rh, pw, ph


def _tien_xu_ly(bgr_ds, rw, rh, pw, ph):
    """danh sách BGR → NCHW float32 [-1,1] (letterbox: resize giữ tỉ lệ + đệm lặp biên tới bội 32)"""
    n = len(bgr_ds)
    x = np.empty((n, 3, ph, pw), np.float32)
    for i, bgr in enumerate(bgr_ds):
        im = cv2.resize(bgr, (rw, rh), interpolation=cv2.INTER_AREA if bgr.shape[1] > rw else cv2.INTER_LINEAR)
        if pw != rw or ph != rh:
            im = cv2.copyMakeBorder(im, 0, ph - rh, 0, pw - rw, cv2.BORDER_REPLICATE)
        im = cv2.cvtColor(im, cv2.COLOR_BGR2RGB).astype(np.float32)
        im = (im - 127.5) / 127.5
        x[i] = im.transpose(2, 0, 1)
    return x


def _provider_cua(sess):
    try:
        return (sess.get_providers() or [_CPU])[0]
    except Exception:
        return _CPU


def _suy_luan(sess, x, provider=None, han=None):
    """→ alpha (n, ph, pw) float32 0..1. 1.2.21 (B3): sess.run chạy trong luồng có hạn (GPU 20 s / CPU 60 s — _han_khung);
    quá hạn → TimeoutError (người gọi đổi provider hoặc báo "tách người treo"), KHÔNG đứng im vô hạn như 1.2.20."""
    pv = provider or _provider_cua(sess)
    if han is None:
        han = _han_khung(pv)
    ten = sess.get_inputs()[0].name
    y = _chay_co_han(lambda: sess.run(None, {ten: x}), han, f"MODNet {pv}")[0]
    return np.clip(y[:, 0], 0.0, 1.0)


def _suy_luan_an_toan(sess, provider, x, du_an=None):
    """suy luận có rơi về CPU: GPU ném lỗi / quá hạn → _danh_dau_gpu_hong, mở phiên CPU, chạy lại; CPU quá hạn → RuntimeError
    "tách người treo" rõ ràng (không treo im). → (alpha, sess, provider) — sess/provider có thể đã đổi sang CPU."""
    try:
        return _suy_luan(sess, x, provider), sess, provider
    except Exception as ex:
        if not _la_gpu(provider):
            if isinstance(ex, TimeoutError):
                raise RuntimeError(f"tách người treo: {ex}") from None
            raise
        _danh_dau_gpu_hong(du_an, provider, ex)
        chung.log(du_an, f"alpha: {provider} lỗi/treo ({str(ex)[-160:]}) → chuyển CPU, chạy tiếp")
    sess, provider = _session(_CPU)
    try:
        return _suy_luan(sess, x, provider), sess, provider
    except TimeoutError as ex:
        raise RuntimeError(f"tách người treo: {ex}") from None


# ---------------------------------------------------------------- guided filter
def _box(x, r):
    return cv2.boxFilter(x, -1, (2 * r + 1, 2 * r + 1), normalize=True, borderType=cv2.BORDER_REFLECT)


def guided(I, p, r=4, eps=5e-4):
    """guided filter xám: I = ảnh dẫn 0..1 float32, p = alpha 0..1 → alpha bám mép ảnh"""
    mI, mp = _box(I, r), _box(p, r)
    cI, cIp = _box(I * I, r), _box(I * p, r)
    vI = cI - mI * mI
    cov = cIp - mI * mp
    a = cov / (vI + eps)
    b = mp - a * mI
    return _box(a, r) * I + _box(b, r)


# ---------------------------------------------------------------- nhất quán thời gian
class _NhatQuan:
    """warp alpha khung trước theo flow Farneback (tính ở 256 px) rồi trộn theo độ tin cậy của alpha mới"""

    def __init__(self, rw, rh):
        self.rw, self.rh = rw, rh
        if rw <= rh:
            self.fw, self.fh = int(round(256 * rw / rh)), 256
        else:
            self.fw, self.fh = 256, int(round(256 * rh / rw))
        self.fw, self.fh = max(32, self.fw), max(32, self.fh)
        self.truoc_gray = None
        self.truoc_alpha = None
        gx, gy = np.meshgrid(np.arange(rw, dtype=np.float32), np.arange(rh, dtype=np.float32))
        self.gx, self.gy = gx, gy

    def ap(self, bgr_nho, alpha):
        """bgr_nho: khung ở (rh, rw); alpha: (rh, rw) float32 → alpha đã trộn"""
        g = cv2.cvtColor(cv2.resize(bgr_nho, (self.fw, self.fh), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        ra = alpha
        if self.truoc_gray is not None:
            khac = float(np.abs(g.astype(np.int16) - self.truoc_gray.astype(np.int16)).mean())
            if khac < 40:   # không phải cắt cảnh
                flow = cv2.calcOpticalFlowFarneback(g, self.truoc_gray, None, 0.5, 3, 15, 3, 5, 1.2, 0)
                sx, sy = self.rw / self.fw, self.rh / self.fh
                flow = cv2.resize(flow, (self.rw, self.rh), interpolation=cv2.INTER_LINEAR)
                mx = self.gx + flow[:, :, 0] * sx
                my = self.gy + flow[:, :, 1] * sy
                cu = cv2.remap(self.truoc_alpha, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                # độ "mép": 1 ở vùng alpha 0.2..0.8, 0 khi chắc chắn (≤0.05 / ≥0.95)
                mep = 1.0 - np.clip((np.abs(alpha - 0.5) - 0.3) / 0.15, 0.0, 1.0)
                # bất đồng lớn (che khuất/chuyển động nhanh) → tin khung mới
                dong_y = 1.0 - np.clip((np.abs(cu - alpha) - 0.35) / 0.25, 0.0, 1.0)
                w_cu = 0.3 * mep * dong_y
                ra = (1.0 - w_cu) * alpha + w_cu * cu
        self.truoc_gray, self.truoc_alpha = g, ra
        return ra


# ---------------------------------------------------------------- tiện ích
def _uu_tien_thap_luong():
    try:
        if os.name == "nt":
            k = ctypes.windll.kernel32
            k.SetThreadPriority(k.GetCurrentThread(), -1)      # THREAD_PRIORITY_BELOW_NORMAL
    except Exception:
        pass


def _kich_thuoc_ra(w, h, canh_ngan):
    if w <= h:
        ow, oh = canh_ngan, int(round(h * canh_ngan / w))
    else:
        oh, ow = canh_ngan, int(round(w * canh_ngan / h))
    return ow // 2 * 2, oh // 2 * 2


# ---------------------------------------------------------------- khoá GPU giữa các tiến trình (1.2.19)
def _khoa_gpu(du_an, cho_toi_da=7200):
    """khoá tệp <du_lieu>/alpha-gpu.lock: chỉ MỘT tiến trình chạy MODNet một lúc (DML/CoreML và cả CPU — tránh giẫm nhau).
    Tiến trình chết tự nhả. Chờ tối đa 2 giờ rồi chạy luôn (không chặn vĩnh viễn)."""
    p = os.path.join(chung.duong("du_lieu"), "alpha-gpu.lock")
    t0, da_bao, t_bao = time.time(), False, time.time()
    while True:
        f = open(p, "a+")
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return f
        except OSError:
            f.close()
        if not da_bao:
            chung.log(du_an, "alpha: tiến trình khác đang tách người trên card → chờ lượt (không chạy chồng để GPU không treo)")
            da_bao, t_bao = True, time.time()
        elif time.time() - t_bao > 60:          # nhịp tim: watchdog (cha đếm im 5 phút / Studio 45 phút) không coi chờ lượt là treo
            chung.log(du_an, f"alpha: vẫn chờ lượt card… ({int((time.time() - t0) // 60)} phút)")
            t_bao = time.time()
        if time.time() - t0 > cho_toi_da:
            return None
        time.sleep(2.0)


def _nha_gpu(f):
    if not f:
        return
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)
    except OSError:
        pass
    try:
        f.close()
    except OSError:
        pass


# ---------------------------------------------------------------- chỉ mục khoảng alpha (1.2.19 — chạy lại không tách lại)
def _p_chi_muc(du_an):
    return os.path.join(du_an, "cache", "alpha-index.json")


def _doc_chi_muc(du_an, proxy):
    """[{a, b, duong}] các rãnh alpha đã tạo cho proxy này (cùng ref/cạnh ngắn hiện tại), bỏ tệp đã mất"""
    cm = chung.doc_json(_p_chi_muc(du_an)) or {}
    k = _khoa_chi_muc(proxy)
    ra = [x for x in (cm.get(k) or []) if x.get("duong") and os.path.isfile(x["duong"]) and os.path.getsize(x["duong"]) > 1024]
    return ra


def _khoa_chi_muc(proxy):
    cfg = chung.cau_hinh(); hm = chung.hang_may()
    canh_ngan = int(cfg.get("alpha_canh_ngan") or 0) or int(hm["alpha_canh_ngan"])
    ref = int(cfg.get("alpha_ref") or 0) or int(hm["alpha_ref"])
    return f"{chung.bam(proxy)}|{PHIEN_BAN}|{ref}|{canh_ngan}"


def _ghi_chi_muc(du_an, proxy, a, b, duong):
    import json as _j
    p = _p_chi_muc(du_an)
    cm = chung.doc_json(p) or {}
    k = _khoa_chi_muc(proxy)
    ds = [x for x in (cm.get(k) or []) if x.get("duong") != duong]
    ds.append({"a": round(float(a), 3), "b": round(float(b), 3), "duong": duong, "luc": time.strftime("%Y-%m-%d %H:%M:%S")})
    cm[k] = ds[-40:]
    chung.ghi_json(p, cm)


def _ghi_chi_muc_an_toan(du_an, proxy, a, b, duong):
    """1.2.23 (F-08): ghi chỉ mục dưới khoá tệp (tách sớm + tách theo mẫu chạy ở 2 tiến trình cùng ghi alpha-index.json);
    lỗi ghi → nhật ký (rãnh vẫn dùng được, chỉ là lần sau không dùng lại)"""
    try:
        os.makedirs(os.path.dirname(_p_chi_muc(du_an)), exist_ok=True)
        khoa = getattr(chung, "_khoa_tep", None)
        with open(_p_chi_muc(du_an) + ".lock", "a+") as lk:
            co_khoa = bool(khoa and khoa(lk, True))
            if khoa and not co_khoa:
                chung.log(du_an, "alpha: không khoá được alpha-index.json sau 120 s → ghi không khoá (có thể mất một mục chỉ mục)")
            try:
                _ghi_chi_muc(du_an, proxy, a, b, duong)
            finally:
                if co_khoa:
                    khoa(lk, False)
    except Exception as ex:
        chung.log(du_an, f"alpha: không ghi được chỉ mục rãnh ({type(ex).__name__}: {ex}) — lần sau có thể phải tách lại")


def _cat_alpha(du_an, nguon, a_nguon, a, b, dst):
    """cắt [a,b] (giây gốc) từ rãnh alpha `nguon` bắt đầu ở a_nguon → dst (mã hoá lại cùng tham số, vài giây)"""
    ff = chung.duong("ffmpeg")
    ma, err = chung.chay_ffmpeg([ff, "-v", "error", "-y", "-nostdin", "-ss", f"{max(0.0, a - a_nguon):.3f}", "-i", nguon, "-t", f"{b - a:.3f}",
                                 "-c:v", "libx264", "-preset", "fast", "-crf", "12", "-g", "30", "-pix_fmt", "gray", "-movflags", "+faststart", dst],
                                du_an, f"cắt rãnh alpha {a:.1f}–{b:.1f}s", dur=b - a)
    return ma == 0 and os.path.isfile(dst) and os.path.getsize(dst) > 1024


def _noi_alpha(du_an, manh, dst):
    """nối các mảnh rãnh alpha (cùng cỡ/fps) theo thứ tự thời gian → dst"""
    ff = chung.duong("ffmpeg")
    lst = dst + ".txt"
    with open(lst, "w", encoding="utf-8") as f:
        for m in manh:
            f.write("file '" + m.replace("\\", "/").replace("'", "'\\''") + "'\n")
    ma, err = chung.chay_ffmpeg([ff, "-v", "error", "-y", "-nostdin", "-f", "concat", "-safe", "0", "-i", lst, "-c:v", "libx264", "-preset", "fast", "-crf", "12",
                                 "-g", "30", "-pix_fmt", "gray", "-movflags", "+faststart", dst], du_an, f"nối {len(manh)} mảnh rãnh alpha")
    try:
        os.remove(lst)
    except OSError:
        pass
    return ma == 0 and os.path.isfile(dst) and os.path.getsize(dst) > 1024


def tao_ranh_tai_su_dung(du_an, proxy, a, b, **kw):
    """1.2.19: như tao_ranh(du_an, proxy, a, b) nhưng DÙNG LẠI rãnh đã có trong cache/alpha-index.json:
    - khoảng [a,b] nằm trong rãnh đã có → cắt ra (vài giây) thay vì chạy MODNet lại;
    - chờm ≥ 1 s với rãnh đã có → chỉ tách phần thiếu (đầu/cuối) rồi nối;
    - còn lại → tách mới. Mọi kết quả ghi vào chỉ mục. → đường rãnh (bắt đầu đúng tại a) hoặc None nếu huỷ."""
    a = max(0.0, float(a)); b = float(b)
    if b - a <= 0.05:
        return tao_ranh(du_an, proxy, a, b, **kw)
    ds = _doc_chi_muc(du_an, proxy)
    cache = os.path.join(du_an, "cache"); os.makedirs(cache, exist_ok=True)
    h = chung.bam({"proxy": chung.bam(proxy), "a": round(a, 3), "b": round(b, 3), "v": PHIEN_BAN, "tsd": 1, "k": _khoa_chi_muc(proxy)})
    dst = os.path.join(cache, f"alpha-{h}.mp4")
    if os.path.isfile(dst) and os.path.getsize(dst) > 1024:
        return dst
    eps = 0.05                                             # ≥ 1 khung (24–30 fps): phần thiếu < 1 khung không tách riêng (ffmpeg -t ra 0 khung)
    for x in ds:                                           # 1) nằm trọn trong rãnh đã có
        if x["a"] <= a + eps and x["b"] >= b - eps:
            if abs(x["a"] - a) <= eps and abs(x["b"] - b) <= eps:
                return x["duong"]
            chung.log(du_an, f"alpha: dùng lại rãnh {x['a']:.1f}–{x['b']:.1f}s (cắt {a:.1f}–{b:.1f}s, không tách lại)")
            if _cat_alpha(du_an, x["duong"], x["a"], a, b, dst):
                _ghi_chi_muc_an_toan(du_an, proxy, a, b, dst)
                return dst
            break
    tot = None
    for x in ds:                                           # 2) chờm nhiều nhất
        giao = min(b, x["b"]) - max(a, x["a"])
        if giao >= 1.0 and (tot is None or giao > tot[0]):
            tot = (giao, x)
    if tot:
        x = tot[1]
        chung.log(du_an, f"alpha: chờm rãnh {x['a']:.1f}–{x['b']:.1f}s → chỉ tách phần thiếu của {a:.1f}–{b:.1f}s")
        manh = []
        if a < x["a"] - eps:
            p1 = tao_ranh(du_an, proxy, a, x["a"], **kw)
            if not p1:
                return None
            manh.append(p1)
        giua = os.path.join(cache, f"alpha-{h}-giua.mp4")
        ga, gb = max(a, x["a"]), min(b, x["b"])
        if not _cat_alpha(du_an, x["duong"], x["a"], ga, gb, giua):
            return tao_ranh(du_an, proxy, a, b, **kw)
        manh.append(giua)
        if b > x["b"] + eps:
            p2 = tao_ranh(du_an, proxy, x["b"], b, **kw)
            if not p2:
                return None
            manh.append(p2)
        if len(manh) == 1:
            os.replace(giua, dst)
        elif not _noi_alpha(du_an, manh, dst):
            return tao_ranh(du_an, proxy, a, b, **kw)
        try:
            os.remove(giua)
        except OSError:
            pass
        _ghi_chi_muc_an_toan(du_an, proxy, a, b, dst)
        return dst
    p = tao_ranh(du_an, proxy, a, b, **kw)                 # 3) tách mới
    if p:
        _ghi_chi_muc_an_toan(du_an, proxy, a, b, p)
    return p


def gop_doan(doan, a=None, b=None, khe=1.0):
    """1.2.24: sắp + gộp các đoạn (giây) chờm nhau hoặc cách nhau < khe; cắt vào [a, b] nếu có. Bỏ đoạn rỗng."""
    ds = []
    for p, q in sorted((float(x), float(y)) for x, y in (doan or [])):
        if a is not None:
            p = max(p, float(a))
        if b is not None:
            q = min(q, float(b))
        if q - p <= 1e-3:
            continue
        if ds and p <= ds[-1][1] + khe:
            ds[-1][1] = max(ds[-1][1], q)
        else:
            ds.append([p, q])
    return [(round(p, 3), round(q, 3)) for p, q in ds]


def _khung_den(du_an, mau, n, fps, dst):
    """n khung mặt nạ ĐEN (không có người) cùng cỡ với rãnh `mau` → dst (cùng tham số mã hoá rãnh alpha)"""
    info = chung.ffprobe(mau) or {}
    w, h = int(info.get("w") or 0), int(info.get("h") or 0)
    if w <= 0 or h <= 0 or n <= 0:
        return False
    ff = chung.duong("ffmpeg")
    ma, err = chung.chay_ffmpeg([ff, "-v", "error", "-y", "-nostdin", "-f", "lavfi", "-i", f"color=c=black:s={w}x{h}:r={fps:.4f}",
                                 "-frames:v", str(int(n)), "-c:v", "libx264", "-preset", "fast", "-crf", "12", "-g", "30", "-pix_fmt", "gray",
                                 "-r", f"{fps:.4f}", "-movflags", "+faststart", dst], du_an, f"rãnh alpha trống {n} khung")
    return ma == 0 and os.path.isfile(dst) and os.path.getsize(dst) > 200


def _so_khung(p, fps):
    info = chung.ffprobe(p) or {}
    n = int(info.get("nb_frames") or 0)
    if n <= 0:
        n = int(round(float(info.get("dur") or 0) * fps))
    return n


def tao_ranh_theo_doan(du_an, proxy, doan, a, b, **kw):
    """1.2.24: rãnh alpha phủ [a, b] (giây gốc, bắt đầu đúng tại a) nhưng CHỈ tách người trong các `doan` (giây gốc);
    ngoài các đoạn = mặt nạ đen (không có người — ở đó không có lớp nào cần người). Trước 1.2.24 tách cả khoảng [a, b]
    (đo 17/11 trên 4 video: thừa 56–83% thời gian tách người). Mỗi đoạn đi qua tao_ranh_tai_su_dung (dùng lại/nối rãnh đã có).
    Căn khung: đếm khung thật của từng mảnh, khoảng đen bù cho đúng khung bắt đầu của đoạn kế (không trôi theo số mảnh).
    Rãnh ghép KHÔNG ghi vào chỉ mục (có vùng đen — không được dùng lại như rãnh thật). → đường rãnh hoặc None nếu huỷ/lỗi."""
    a = max(0.0, float(a)); b = float(b)
    ds = gop_doan(doan, a, b)
    if not ds:
        return None
    if len(ds) == 1 and ds[0][0] - a < 0.05 and b - ds[-1][1] < 0.05:
        return tao_ranh_tai_su_dung(du_an, proxy, a, b, **kw)
    info = chung.ffprobe(proxy) or {}
    fps = float(info.get("fps") or 0)
    if fps <= 0:
        return tao_ranh_tai_su_dung(du_an, proxy, a, b, **kw)
    cache = os.path.join(du_an, "cache"); os.makedirs(cache, exist_ok=True)
    h = chung.bam({"proxy": chung.bam(proxy), "a": round(a, 3), "b": round(b, 3), "doan": ds, "v": PHIEN_BAN, "td": 1, "k": _khoa_chi_muc(proxy)})
    dst = os.path.join(cache, f"alpha-doan-{h}.mp4")
    if os.path.isfile(dst) and os.path.getsize(dst) > 1024:
        return dst
    can = sum(q - p for p, q in ds)
    chung.log(du_an, f"alpha: tách người {len(ds)} đoạn, cộng {can:.1f}s trong khoảng {a:.1f}–{b:.1f}s (bỏ {max(0.0, (b - a) - can):.1f}s không cần)")
    manh, tam, k_hien = [], [], 0                      # k_hien: số khung đã có trong rãnh ghép (tính từ a)
    try:
        for i, (p, q) in enumerate(ds):
            r = tao_ranh_tai_su_dung(du_an, proxy, p, q, **kw)
            if not r:
                return None
            k_dau = int(round((p - a) * fps))
            if k_dau > k_hien:
                den = os.path.join(cache, f"alpha-doan-{h}-den{i}.mp4")
                if not _khung_den(du_an, r, k_dau - k_hien, fps, den):
                    return tao_ranh_tai_su_dung(du_an, proxy, a, b, **kw)
                manh.append(den); tam.append(den); k_hien = k_dau
            manh.append(r); k_hien += _so_khung(r, fps)
        k_cuoi = int(round((b - a) * fps))
        if k_cuoi > k_hien:
            den = os.path.join(cache, f"alpha-doan-{h}-den-cuoi.mp4")
            if _khung_den(du_an, manh[-1], k_cuoi - k_hien, fps, den):
                manh.append(den); tam.append(den)
        if not _noi_alpha(du_an, manh, dst):
            return tao_ranh_tai_su_dung(du_an, proxy, a, b, **kw)
        return dst
    finally:
        for x in tam:
            try:
                os.remove(x)
            except OSError:
                pass


# ---------------------------------------------------------------- rãnh alpha
def tao_ranh(du_an, proxy, a=None, b=None, uu_tien_thap=True, huy=None, provider=None, batch=None, ref=None, do_toc_do=None, rieng=True):
    """→ du_an/cache/alpha-<hash>.mp4 (xám 8-bit, cạnh ngắn 720, libx264 crf 12 -g 30) hoặc None nếu huỷ.
    rieng=True: chạy trong tiến trình Python riêng ưu tiên thấp (GPU treo/reset chỉ chết tiến trình con; DML lỗi → tự chạy lại CPU).
    do_toc_do: dict (tuỳ) nhận {"ms_khung","ms_suy_luan","ms_hau_ky","provider","khung"}."""
    if rieng:
        return _tao_ranh_rieng(du_an, proxy, a, b, uu_tien_thap, huy, provider, batch, ref, do_toc_do)
    return _tao_ranh_trong(du_an, proxy, a, b, uu_tien_thap, huy, provider, batch, ref, do_toc_do)


def _tao_ranh_rieng(du_an, proxy, a, b, uu_tien_thap, huy, provider, batch, ref, do_toc_do):
    """1.2.23 (T3-01): con báo lỗi GỐC bằng dòng `@@LOI {"loai","thong_bao"}` → cha không coi là TREO; loại ổ đầy / CPU quá chậm /
    proxy hỏng → báo thẳng (LoiAlpha), không thử provider khác (cũng hỏng y hệt); hết cách → lỗi cuối kèm lý do gốc, không câu chung chung."""
    import json, subprocess
    pv = provider or provider_mac_dinh()
    thu = [pv] + (["CPUExecutionProvider"] if pv != "CPUExecutionProvider" else [])
    ly_do_cuoi = ""
    for p_ in thu:
        cmd = [chung.duong("python"), os.path.abspath(__file__), "--ranh", du_an, proxy, "" if a is None else str(a), "" if b is None else str(b),
               p_, "" if batch is None else str(batch), "" if ref is None else str(ref), "1" if uu_tien_thap else "0"]
        p = chung.popen(cmd, stdout=subprocess.PIPE, uu_tien_thap=uu_tien_thap)
        dong = []

        def _doc():
            for d in p.stdout:
                d = d.decode("utf-8", "replace").rstrip()
                dong.append(d)
                if not d.startswith(("@@KQ ", "@@LOI ")) and d.strip():
                    print(d, flush=True)     # tiến độ của tiến trình con (đã ghi nhat-ky.txt ở con)
        t = threading.Thread(target=_doc, daemon=True); t.start()
        t_bat, n_dong, t_dong = time.time(), 0, time.time()
        while p.poll() is None:
            if huy and huy():
                try:
                    p.terminate()
                except Exception:
                    pass
                _cho_tien_trinh(p, 30)                     # T3-01: không chờ vô hạn — quá 30 s thì kill
                chung.log(du_an, "alpha: đã huỷ (tiến trình con)")
                return None
            if len(dong) != n_dong:
                n_dong, t_dong = len(dong), time.time()
            # 1.2.19 (B3): WATCHDOG — con không in tiến độ > 5 phút (GPU kẹt: 887A0006 / CUDA) hoặc chạy quá trần (GPU 4 giờ; CPU 12 giờ
            # vì video dài tách cả cuộn trên CPU có thể > 4 giờ — 1.2.18 không có trần) → giết, thử provider kế
            tran = 12 * 3600 if (p_ or "").startswith("CPU") else 4 * 3600
            if time.time() - t_dong > 300 or time.time() - t_bat > tran:
                try:
                    p.kill()
                except Exception:
                    pass
                _cho_tien_trinh(p, 30)
                im = int(time.time() - t_dong)
                chung.log(du_an, f"alpha: tiến trình con ({p_}) TREO (im {im} s) → đã tắt, thử cách khác")
                ly_do_cuoi = f"tiến trình tách người ({p_}) im lặng {im} s (card/CPU kẹt) — đã tắt"
                dong.append("@@TREO")
                break
            time.sleep(0.3)
        if dong and dong[-1] == "@@TREO":
            continue
        t.join(timeout=5)
        kq = next((d for d in reversed(dong) if d.startswith("@@KQ ")), None)
        if p.returncode == 0 and kq:
            j = json.loads(kq[5:])
            if isinstance(do_toc_do, dict):
                do_toc_do.update(j.get("toc_do", {}))
            return j.get("duong")
        bl = next((d for d in reversed(dong) if d.startswith("@@LOI ")), None)
        loai, tb = "khac", ""
        if bl:
            try:
                jl = json.loads(bl[6:])
                loai, tb = str(jl.get("loai") or "khac"), str(jl.get("thong_bao") or "")
            except ValueError:
                tb = bl[6:]
        tb = tb or (dong[-1] if dong else f"tiến trình con thoát mã {p.returncode}, không in gì")
        chung.log(du_an, f"alpha: tiến trình con ({p_}) lỗi mã {p.returncode} [{loai}]: {tb[:240]}")
        ly_do_cuoi = tb
        if loai in LOAI_KHONG_THU_LAI:
            raise LoiAlpha(loai, tb)
    raise LoiAlpha("khac", "alpha: không tạo được rãnh alpha — " + (ly_do_cuoi[:300] or "không rõ lý do (xem nhật ký)"))


def _tao_ranh_trong(du_an, proxy, a=None, b=None, uu_tien_thap=True, huy=None, provider=None, batch=None, ref=None, do_toc_do=None):
    """phiên bản chạy trong tiến trình hiện tại (tiến trình con gọi hàm này).
    1.2.23 (T3-01): đường ống đọc → suy luận → hậu kỳ → ghi KHÔNG còn chỗ chờ vô hạn: mọi put/get hàng đợi có hạn ngắn trong vòng kiểm
    cờ dừng/lỗi; lỗi/huỷ → giết ffmpeg đọc (chưa đọc hết) + ffmpeg ghi, rút hàng TRƯỚC khi chờ; mọi wait có hạn rồi kill. Lỗi ném ra là
    LoiAlpha đã phân loại (ổ đầy, CPU quá chậm, proxy, ghi lỗi) — tiến trình con in @@LOI để cha báo thẳng, không coi là TREO.
    1.2.23 (F-08): xong → ghi cache/alpha-index.json; sau khi lấy được khoá card đọc lại chỉ mục — rãnh phủ [a,b] vừa được tiến trình
    khác (tách sớm cả video) làm xong thì cắt ra từ đó, không chạy MODNet lại."""
    cfg = chung.cau_hinh()
    hm = chung.hang_may()
    canh_ngan = int(cfg.get("alpha_canh_ngan") or 0) or int(hm["alpha_canh_ngan"])
    ref_chuan = int(cfg.get("alpha_ref") or 0) or int(hm["alpha_ref"])
    ref = ref or ref_chuan
    cache = os.path.join(du_an, "cache")
    info = chung.ffprobe(proxy)
    if not info:
        raise LoiAlpha("proxy", f"tách người: không đọc được video proxy {os.path.basename(str(proxy))} — chạy lại bước đọc (proxy có thể đã bị xoá/hỏng).")
    W, H, fps = info["w"], info["h"], info["fps"]
    canh_ngan = min(int(canh_ngan), int(min(W, H)))          # 1.2.21: rãnh ra không to hơn proxy (phóng to mặt nạ chỉ tốn CPU, không thêm nét)
    a = 0.0 if a is None else max(0.0, float(a))
    b = info["dur"] if b is None else min(info["dur"], float(b))
    os.makedirs(cache, exist_ok=True)
    try:                                                     # 1.2.21: .tmp.mp4 mồ côi của lần bị giết trước (không chạm > 2 phút) → xoá
        for ten in os.listdir(cache):
            if ten.startswith("alpha-") and ten.endswith((".tmp.mp4", ".err.txt")):
                p_ = os.path.join(cache, ten)
                if time.time() - os.path.getmtime(p_) > 120:
                    os.remove(p_)
    except OSError:
        pass
    h = chung.bam({"proxy": chung.bam(proxy), "a": round(a, 3), "b": round(b, 3), "v": PHIEN_BAN, "ref": ref, "ra": canh_ngan})
    dst = os.path.join(cache, f"alpha-{h}.mp4")
    ghi_cm = ref == ref_chuan                                 # chỉ mục khoá theo ref chuẩn — rãnh ref ép riêng (đo chuẩn) không lẫn vào
    if os.path.isfile(dst) and os.path.getsize(dst) > 1024:
        chung.log(du_an, f"alpha: dùng cache {os.path.basename(dst)}")
        if ghi_cm:
            _ghi_chi_muc_an_toan(du_an, proxy, a, b, dst)
        return dst
    tr = chung.o_dia_trong_gb(cache)
    if tr is not None and tr < O_TOI_THIEU_GB:               # ổ đầy: báo ngay, không chờ khoá card rồi hỏng giữa chừng
        raise _phan_loai(OSError(28, "No space left on device"), cache, provider)
    if uu_tien_thap:
        _uu_tien_thap_luong()
    khoa_gpu = None
    try:
        # 1.2.19: hai tiến trình cùng dùng DML (tách sớm + tách theo mẫu, hoặc 2 việc) → GPU 887A0006 → xếp lượt
        # 1.2.21 (B3): chờ quá alpha_cho_khoa_gpu_giay (7200) → không chờ nữa, chạy CPU (không khoá) — không treo
        cho_khoa = float(cfg.get("alpha_cho_khoa_gpu_giay", 7200) or 7200)
        khoa_gpu = _khoa_gpu(du_an, cho_toi_da=cho_khoa)
        if khoa_gpu is None:
            chung.log(du_an, f"alpha: chờ lượt card quá {cho_khoa / 60:.0f} phút → chạy CPU, không chờ nữa")
            provider = _CPU
        if ghi_cm and b - a > 0.05:                          # F-08: trong lúc chờ lượt, tiến trình khác có thể đã tách xong khoảng phủ [a,b]
            for x in _doc_chi_muc(du_an, proxy):
                if x["a"] <= a + 0.05 and x["b"] >= b - 0.05 and os.path.abspath(x["duong"]) != os.path.abspath(dst):
                    chung.log(du_an, f"alpha: rãnh {x['a']:.1f}–{x['b']:.1f}s đã có (việc khác vừa tách xong) → cắt {a:.1f}–{b:.1f}s, không tách lại")
                    if _cat_alpha(du_an, x["duong"], x["a"], a, b, dst):
                        _nha_gpu(khoa_gpu)
                        khoa_gpu = None
                        _ghi_chi_muc_an_toan(du_an, proxy, a, b, dst)
                        return dst
                    break
        sess, provider = _session(provider)
    except BaseException:
        _nha_gpu(khoa_gpu)
        raise
    if batch is None:   # DML trên card 2 GB: batch > 1 ở 512 làm GPU treo (887A0006) → 1; CoreML: shape cố định nhanh nhất → 1; CPU: 2
        batch = 1 if provider in ("DmlExecutionProvider", "CoreMLExecutionProvider") else 2
        # 1.2.19: KHÔNG dùng batch 4 cho DML — đo chuẩn nhanh hơn ~22 % nhưng dựng thật trên card 6 GB GPU báo 887A0006
        # "will not respond" sau vài trăm khung ở MỌI đoạn, rơi về batch 1/CPU còn chậm hơn. Giữ batch 1 như 1.2.18 (ổn định).
    rw, rh, pw, ph = _kich_thuoc_mang(W, H, ref)
    ow, oh = _kich_thuoc_ra(W, H, canh_ngan)
    r_guided = max(2, int(round(4 * min(ow, oh) / 720)))
    n_du_kien = max(1, int(round((b - a) * fps)))
    chung.log(du_an, f"alpha: {provider} mạng {pw}x{ph} → ra {ow}x{oh}, {a:.1f}–{b:.1f}s ≈{n_du_kien} khung, batch {batch}")
    ff = chung.duong("ffmpeg")
    cmd_doc = [ff, "-v", "error", "-nostdin"]
    if a > 0:
        cmd_doc += ["-ss", f"{a:.3f}"]
    cmd_doc += ["-i", proxy, "-t", f"{b - a:.3f}", "-an", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    tam = dst + ".tmp.mp4"
    err_ghi_p = dst + ".err.txt"
    err_doc_p = dst + ".doc.err.txt"          # T3-04: stderr của ffmpeg ĐỌC proxy (trước: DEVNULL — proxy hỏng giữa chừng không ai biết)
    for p_ in (tam, err_ghi_p, err_doc_p):
        try:
            os.remove(p_)       # dọn lần huỷ dở trước
        except OSError:
            pass
    cmd_ghi = [ff, "-v", "error", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{ow}x{oh}", "-r", f"{fps:.4f}",
               "-i", "-", "-c:v", "libx264", "-preset", "fast", "-crf", "12", "-g", "30", "-pix_fmt", "gray", "-movflags", "+faststart", tam]
    p_doc = p_ghi = None
    try:
        p_doc = _popen_ghi_loi(cmd_doc, stdout=-1, uu_tien_thap=uu_tien_thap, err_path=err_doc_p)
        p_ghi = _popen_ghi_loi(cmd_ghi, stdin=-1, uu_tien_thap=uu_tien_thap, err_path=err_ghi_p)
    except BaseException as ex:
        _nha_gpu(khoa_gpu)
        if p_doc is not None:
            try:
                p_doc.kill()
            except Exception:
                pass
        raise _phan_loai(ex, cache, provider) from None
    q_vao, q_ra = queue.Queue(maxsize=batch * 6), queue.Queue(maxsize=batch * 6)     # 1.2.21: hàng đợi sâu hơn → suy luận không chờ đọc/ghi
    dung = threading.Event()          # dừng đọc
    bo = threading.Event()            # lỗi/huỷ: hậu kỳ bỏ ngay, không ghi tiếp
    loi = []
    doc_het = {"eof": False, "n": 0, "cho_tu": None}       # T3-04: n = khung đã đọc; cho_tu = lúc bắt đầu chờ ffmpeg nhả khung (None = không chờ)
    im_toi_da = _im_toi_da_doc()
    try:
        from doc.ong_khung import so_khung_mong
    except ImportError:                                       # chạy alpha.py như tiến trình riêng (--ranh): thư mục doc/ trên sys.path
        from ong_khung import so_khung_mong
    n_mong = so_khung_mong(info, fps, a, b)                   # theo thời lượng HÌNH của proxy (nb_frames/fps) — không đổ tội tiếng dài hơn hình
    n_gf = 2 if int(chung.phan_cung().get("luong") or 0) >= 8 else 1       # 1.2.21: guided filter (độc lập từng khung) chạy 2 luồng khi máy ≥ 8 luồng

    def _dat(q, x, thoi):
        """put có hạn: bên lấy đã chết (thoi() đúng) → bỏ, KHÔNG chặn vô hạn (T3-01)"""
        while True:
            try:
                q.put(x, timeout=0.5)
                return True
            except queue.Full:
                if thoi():
                    return False

    def doc_luong():
        n = W * H * 3
        try:
            while not dung.is_set():
                doc_het["cho_tu"] = time.time()
                buf = p_doc.stdout.read(n)
                doc_het["cho_tu"] = None
                if len(buf) < n:
                    doc_het["eof"] = True
                    break
                doc_het["n"] += 1
                if not _dat(q_vao, np.frombuffer(buf, np.uint8).reshape(H, W, 3), dung.is_set):
                    break
        except Exception as ex:
            if not dung.is_set():
                loi.append(ex)
        finally:
            doc_het["cho_tu"] = None
            _dat(q_vao, None, dung.is_set)

    nq = _NhatQuan(rw, rh)
    dem = {"n": 0, "post": 0.0}

    def _guided_khung(bgr, al):
        """phần độc lập từng khung: phóng alpha + ảnh dẫn xám (INTER_LINEAR — 1.2.21, CUBIC không thêm nét cho ảnh dẫn) + guided → bytes"""
        al = cv2.resize(al, (ow, oh), interpolation=cv2.INTER_LINEAR)
        dan = cv2.cvtColor(cv2.resize(bgr, (ow, oh), interpolation=cv2.INTER_LINEAR), cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
        al = np.clip(guided(dan, al, r_guided, 5e-4), 0.0, 1.0)
        return (al * 255.0 + 0.5).astype(np.uint8).tobytes()

    def hau_ky_luong():
        """nhất quán thời gian (tuần tự — cần alpha khung trước) → guided filter n_gf luồng (giữ thứ tự bằng future) → ghi ffmpeg"""
        from concurrent.futures import ThreadPoolExecutor
        # 1.2.24 (B4): hạ ưu tiên hậu kỳ CHỈ khi cả bước chạy ưu tiên thấp (tách sớm lúc đọc). Lúc DỰNG, tách người là đường găng —
        # hạ ưu tiên riêng luồng hậu kỳ làm nó bị luồng vẽ chữ / x264 (ưu tiên thường) giành hết CPU → hàng đợi đầy → suy luận đứng chờ
        thap = _uu_tien_thap_luong if uu_tien_thap else None
        if thap:
            thap()
        cho = []                                             # [(t0, future)] theo thứ tự khung
        try:
            with ThreadPoolExecutor(max_workers=n_gf, initializer=thap) as ex:
                def _xa(toi_da):
                    while len(cho) > toi_da and not bo.is_set():
                        t0_, f_ = cho.pop(0)
                        p_ghi.stdin.write(f_.result())
                        dem["n"] += 1
                        dem["post"] += time.time() - t0_
                while not bo.is_set():
                    try:
                        m = q_ra.get(timeout=0.5)
                    except queue.Empty:
                        continue
                    if m is None:
                        _xa(0)
                        break
                    bgr, al = m
                    t0 = time.time()
                    nho = cv2.resize(bgr, (rw, rh), interpolation=cv2.INTER_AREA)
                    al = nq.ap(nho, al)
                    cho.append((t0, ex.submit(_guided_khung, bgr, al)))
                    _xa(n_gf * 2)                            # giữ ≤ 2×n_gf khung đang lọc; ghi theo đúng thứ tự
        except Exception as ex:
            if not bo.is_set():
                loi.append(ex)

    def _lay_vao():
        """get có hạn: luồng đọc chết / hậu kỳ lỗi → không chờ vô hạn"""
        while True:
            try:
                return q_vao.get(timeout=0.5)
            except queue.Empty:
                if loi:
                    raise loi[0]
                if not t_doc.is_alive() and q_vao.empty():
                    return None
                c = doc_het["cho_tu"]                        # T3-04: ffmpeg đọc proxy không nhả khung mới quá im_toi_da → treo (trước: chờ vô hạn)
                if c is not None and time.time() - c > im_toi_da:
                    raise RuntimeError(f"không đọc được proxy: giải mã đứng im {time.time() - c:.0f} s không ra khung (treo) "
                                       f"sau {doc_het['n']} khung — đã tắt")

    def _dua_ra(x):
        if not _dat(q_ra, x, lambda: bool(loi) or not t_hau.is_alive()):
            if loi:
                raise loi[0]
            raise RuntimeError("hậu kỳ tách người dừng bất thường (không còn luồng ghi)")

    t_doc = threading.Thread(target=doc_luong, daemon=True); t_doc.start()
    t_hau = threading.Thread(target=hau_ky_luong, daemon=True); t_hau.start()
    t_bd, t_sl, n_sl, t_bao = time.time(), 0.0, 0, time.time()
    bi_huy = False
    tron_ven = False
    loi_goc = None
    ma_ghi = None
    # 1.2.21 (B3): ĐO TỐC ĐỘ THẬT — sau 30 khung đầu, GPU chậm > 5× số đo nang_luc.tach_nguoi.ms_khung_540 (card "sống" nhưng kẹt
    # sau lỗi CUDA: 0,9 s/khung thay vì 46 ms) → thử 5 khung CPU, CPU nhanh hơn → chuyển CPU cho phần còn lại
    kiem_cham = _la_gpu(provider)
    try:
        het = False
        while not het:
            lo = []
            while len(lo) < batch:
                f = _lay_vao()
                if f is None:
                    het = True
                    break
                lo.append(f)
            if huy and huy():
                bi_huy = True
                break
            if not lo:
                break
            n_that = len(lo)
            while len(lo) < batch:      # giữ shape cố định cho DML
                lo.append(lo[-1])
            x = _tien_xu_ly(lo, rw, rh, pw, ph)
            t0 = time.time()
            al = None
            # 1.2.19: DML lỗi giữa chừng với batch > 1 (card 6 GB sau vài trăm khung) → thử lại DML batch 1 trước khi rơi về CPU (chậm ~8×)
            # 1.2.21 (B3): chỉ khi lỗi THẬT (không phải quá hạn); vẫn lỗi → _suy_luan_an_toan đánh dấu card hỏng + CPU, không treo
            if provider == "DmlExecutionProvider" and batch > 1:
                try:
                    al = _suy_luan(sess, x, provider)
                except TimeoutError:
                    pass
                except Exception as ex:
                    chung.log(du_an, f"alpha: {provider} lỗi ({str(ex)[-300:]}) → thử lại DML batch 1")
                    with _KHOA:
                        _SESS.pop(provider, None)
                    try:
                        sess, provider = _session("DmlExecutionProvider")
                        if provider == "DmlExecutionProvider":
                            al = np.concatenate([_suy_luan(sess, x[i:i + 1], provider) for i in range(n_that)], 0)
                            batch = 1
                    except Exception as ex2:
                        chung.log(du_an, f"alpha: DML batch 1 cũng lỗi ({str(ex2)[-200:]})")
            if al is None:
                al, sess, provider = _suy_luan_an_toan(sess, provider, x, du_an)
            t_sl += time.time() - t0
            n_sl += n_that
            for i in range(n_that):
                _dua_ra((lo[i], np.ascontiguousarray(al[i, :rh, :rw])))
            if kiem_cham and n_sl >= 30:
                kiem_cham = False
                if _la_gpu(provider):
                    ms_gpu = 1000.0 * t_sl / max(1, n_sl)
                    nl_tn = ((chung.phan_cung().get("nang_luc") or {}).get("tach_nguoi") or {})
                    ms_chuan = float(nl_tn.get("ms_khung_540") or 0)
                    mang = nl_tn.get("mang") or []
                    if ms_chuan and len(mang) == 2 and mang[0] and mang[1]:
                        ms_chuan *= (pw * ph) / float(mang[0] * mang[1])      # quy về cỡ mạng đang chạy
                    if ms_chuan and ms_gpu > 5 * ms_chuan:
                        chung.log(du_an, f"alpha: GPU chậm bất thường ({ms_gpu:.0f} ms/khung, chuẩn {ms_chuan:.0f}) → chuyển CPU nếu CPU nhanh hơn")
                        ms_cpu = None
                        if nl_tn.get("provider") == _CPU and ms_chuan:
                            ms_cpu = ms_chuan
                        else:
                            try:                                       # đo 5 khung CPU trên lô vừa chạy (kết quả bỏ, chỉ lấy giờ)
                                s_cpu, _ = _session(_CPU)
                                t1 = time.time()
                                for _ in range(5):
                                    _suy_luan(s_cpu, x[:1], _CPU)
                                ms_cpu = 1000.0 * (time.time() - t1) / 5
                            except Exception as ex:
                                chung.log(du_an, f"alpha: đo CPU lỗi ({str(ex)[-120:]}) — giữ {provider}")
                        if ms_cpu is not None and ms_cpu < ms_gpu:
                            chung.log(du_an, f"alpha: GPU chậm bất thường ({ms_gpu:.0f} ms/khung) → chuyển CPU ({ms_cpu:.0f} ms/khung) cho phần còn lại")
                            sess, provider = _session(_CPU)
                        elif ms_cpu is not None:
                            chung.log(du_an, f"alpha: CPU {ms_cpu:.0f} ms/khung không nhanh hơn → giữ {provider}")
            if time.time() - t_bao > 2.0:
                t_bao = time.time()
                chung.log(du_an, f"alpha: {n_sl}/{n_du_kien} khung, {1000 * t_sl / max(1, n_sl):.0f} ms/khung suy luận")
            if loi:
                raise loi[0]
        tron_ven = not bi_huy
    except BaseException as ex:                # noqa — giữ lỗi GỐC, dọn đường ống rồi mới ném (đã phân loại)
        loi_goc = ex
    finally:
        # T3-01: dọn KHÔNG chờ vô hạn — dừng đọc → (chưa đọc hết / lỗi / huỷ) giết ffmpeg đọc → rút hàng vào → kết thúc hậu kỳ
        # (trọn vẹn: gửi None rồi chờ ghi hết; lỗi/huỷ: bỏ + giết ffmpeg ghi) → mọi wait có hạn rồi kill → nhả khoá card
        dung.set()
        if not tron_ven or not doc_het["eof"]:
            try:
                p_doc.kill()
            except Exception:
                pass
        try:
            while True:
                q_vao.get_nowait()
        except queue.Empty:
            pass
        if tron_ven:
            if not _dat(q_ra, None, lambda: not t_hau.is_alive()) and not loi:
                loi.append(RuntimeError("hậu kỳ tách người dừng bất thường trước khi ghi xong"))
            t_hau.join(timeout=float(cfg.get("alpha_cho_ghi_giay", 600) or 600))
            if t_hau.is_alive():                             # ffmpeg ghi không nhận dữ liệu (kẹt) → giết, báo rõ
                bo.set()
                try:
                    p_ghi.kill()
                except Exception:
                    pass
                t_hau.join(timeout=10)
                loi.append(RuntimeError("ffmpeg ghi rãnh alpha không nhận dữ liệu (kẹt) — đã tắt"))
        else:
            bo.set()
            try:
                p_ghi.kill()                                  # rãnh dở sẽ bỏ — giết ngay để luồng hậu kỳ không kẹt ở stdin.write
            except Exception:
                pass
            t_hau.join(timeout=10)
        try:
            p_ghi.stdin.close()
        except Exception:
            pass
        ma_ghi = _cho_tien_trinh(p_ghi, 300 if tron_ven else 10)
        ma_doc = _cho_tien_trinh(p_doc, 10)
        t_doc.join(timeout=5)
        _nha_gpu(khoa_gpu)
    err_ghi = _duoi_tep(err_ghi_p)
    err_doc = _duoi_tep(err_doc_p).strip()
    if loi_goc is None and loi:
        loi_goc = loi[0]
    if loi_goc is None and tron_ven and ma_ghi != 0:
        loi_goc = RuntimeError(f"ffmpeg ghi rãnh alpha thoát mã {ma_ghi}")
    if loi_goc is None and tron_ven:
        # T3-04: đọc proxy xong (EOF) nhưng ffmpeg đọc thoát mã ≠ 0 hoặc thiếu khung (proxy hỏng phần đuôi / ổ bị rút) → KHÔNG nhận
        # rãnh cụt (trước: n_sl > 0 là đủ → rãnh alpha thiếu nửa sau được cache theo băm, dựng ra người không tách ở phần đó)
        # câu NGẮN (LoiAlpha chỉ giữ ~160 ký tự cuối) — đuôi stderr của ffmpeg đọc ghi riêng vào nhật ký
        if ma_doc not in (0, None):
            loi_goc = RuntimeError(f"không đọc được proxy: ffmpeg đọc proxy thoát mã {ma_doc} sau {doc_het['n']} khung")
        elif n_mong and doc_het["n"] < n_mong * 0.97 - 2:
            loi_goc = RuntimeError(f"không đọc được proxy: chỉ đọc được {doc_het['n']}/{int(round(n_mong))} khung "
                                   f"(proxy hỏng phần đuôi hoặc giải mã chết giữa chừng)")
        if loi_goc is not None and err_doc:
            chung.log(du_an, f"alpha: ffmpeg đọc proxy báo: {err_doc.splitlines()[-1][-300:]}")
    if loi_goc is not None:
        try:
            os.remove(tam)
        except OSError:
            pass
        if isinstance(loi_goc, (KeyboardInterrupt, SystemExit)):
            raise loi_goc
        lg = _phan_loai(loi_goc, cache, provider, err_ghi)
        chung.log(du_an, f"alpha: LỖI GỐC [{lg.loai}] {lg} (sau {n_sl}/{n_du_kien} khung)")
        raise lg from None
    for p_ in (err_ghi_p, err_doc_p):
        try:
            os.remove(p_)
        except OSError:
            pass
    tong = time.time() - t_bd
    kq = {"provider": provider, "khung": n_sl, "ms_suy_luan": round(1000 * t_sl / max(1, n_sl), 1),
          "ms_khung": round(1000 * tong / max(1, n_sl), 1), "ms_hau_ky": round(1000 * dem["post"] / max(1, dem["n"]), 1)}
    if isinstance(do_toc_do, dict):
        do_toc_do.update(kq)
    if bi_huy:
        chung.log(du_an, f"alpha: đã huỷ sau {n_sl} khung")
        try:
            os.remove(tam)
        except Exception:
            pass
        return None
    if n_sl == 0 or not os.path.isfile(tam) or os.path.getsize(tam) < 256:
        raise _phan_loai(RuntimeError(f"alpha: không có khung nào trong {a:.2f}–{b:.2f}s (ffmpeg không trả khung / ghi lỗi)"), cache, provider, err_ghi)
    os.replace(tam, dst)
    if ghi_cm:
        _ghi_chi_muc_an_toan(du_an, proxy, a, b, dst)
    chung.log(du_an, f"alpha: xong {n_sl} khung {tong:.1f}s — {kq['ms_khung']} ms/khung (suy luận {kq['ms_suy_luan']}, hậu kỳ {kq['ms_hau_ky']}) [{provider}]")
    return dst


# ---------------------------------------------------------------- 1 khung (bìa)
def tach_anh(rgb, muc="cao", provider=None):
    """rgb: HxWx3 uint8 (RGB) → alpha float32 HxW 0..1. muc "cao" = MODNet cạnh ngắn 1024 + guided; "thuong" = 512."""
    H, W = rgb.shape[:2]
    bgr = cv2.cvtColor(np.ascontiguousarray(rgb), cv2.COLOR_RGB2BGR)
    ref = 1024 if muc == "cao" else 512
    pv0 = provider or provider_mac_dinh()
    if _GPU_HONG or chung.chi_cpu() or not _la_gpu(pv0):
        # 1.2.24: ảnh đơn chạy CPU (máy không card / card hỏng / chỉ CPU) KHÔNG xếp lượt khoá card — khoá chỉ để tránh hai tiến trình
        # cùng dùng card (DML treo 887A0006). Trước: bìa / mặt nạ xem trước chờ đủ 60 s sau lượt tách sớm cả video (CPU, ưu tiên thấp)
        # rồi mới chạy CPU 1–7 s (đo hồi quy 18/11: bìa 17,9 → 68,7 s, mặt nạ 1,6 → 122 s)
        return _tach_anh_1(bgr, W, H, ref, muc, _CPU)
    # 1.2.19: ảnh đơn xếp lượt card; 1.2.20: chờ quá alpha_cho_khoa_anh_giay (60 s, card treo) → chạy CPU, không khoá
    cho = float((chung.cau_hinh() or {}).get("alpha_cho_khoa_anh_giay", 60) or 60)
    khoa = _khoa_gpu(None, cho_toi_da=cho)
    try:
        if khoa is None:
            chung.log(None, f"tach_anh: chờ lượt card quá {cho:.0f} s → chạy CPU")
            return _tach_anh_1(bgr, W, H, ref, muc, _CPU)
        return _tach_anh_1(bgr, W, H, ref, muc, provider)
    finally:
        _nha_gpu(khoa)


def _tach_anh_1(bgr, W, H, ref, muc, provider):
    """1.2.21 (B3): mỗi lần suy luận có hạn (GPU 20 s / CPU 60 s). GPU lỗi/quá hạn → đánh dấu hỏng, các lần thử còn lại chạy CPU;
    CPU quá hạn → RuntimeError "tách người treo" ngay (không thử thêm 3 cỡ nữa, mỗi cỡ lại chờ 60 s)."""
    al = None
    for thu_ref, thu_pv in ((ref, provider), (768, provider), (512, provider), (512, _CPU)):
        if _GPU_HONG:
            thu_pv = _CPU
        pv = thu_pv or provider_mac_dinh()
        try:
            sess, pv = _session(thu_pv)
            rw, rh, pw, ph = _kich_thuoc_mang(W, H, thu_ref)
            x = _tien_xu_ly([bgr], rw, rh, pw, ph)
            al = _suy_luan(sess, x, pv)[0, :rh, :rw]
            break
        except Exception as ex:
            if _la_gpu(pv):
                _danh_dau_gpu_hong(None, pv, ex)
                chung.log(None, f"tach_anh: {pv} @{thu_ref} lỗi/treo ({str(ex)[:80]}) → thử lại bằng CPU")
                continue
            if isinstance(ex, TimeoutError):
                raise RuntimeError(f"tách người treo: {ex}") from None
            chung.log(None, f"tach_anh: {pv} @{thu_ref} lỗi ({str(ex)[:80]}) → thử lại")
            with _KHOA:          # phiên có thể đã chết → mở lại lần sau
                _SESS.pop(pv, None)
    if al is None:
        raise RuntimeError("tach_anh: MODNet không chạy được")
    al = cv2.resize(al, (W, H), interpolation=cv2.INTER_LINEAR)
    if muc == "cao":
        # MODNet ở 1024 có mép tóc/ngón tay đẹp nhưng hay THỦNG mảng tối, ít tương phản (áo đen, ghế) → lấy LÕI người từ bản 512
        # (đặc, như rãnh video) và NỀN chắc chắn từ bản 512; chỉ dùng bản 1024 ở dải mép.
        try:
            rw, rh, pw, ph = _kich_thuoc_mang(W, H, 512)
            a5 = None
            for pv5 in (provider, _CPU):          # card bận/lỗi → CPU (ảnh đơn ~1 s)
                if _GPU_HONG:
                    pv5 = _CPU
                try:
                    sess, pv5 = _session(pv5)
                    a5 = _suy_luan(sess, _tien_xu_ly([bgr], rw, rh, pw, ph), pv5)[0, :rh, :rw]
                    break
                except Exception as ex5:
                    if _la_gpu(pv5):
                        _danh_dau_gpu_hong(None, pv5, ex5)
                    elif isinstance(ex5, TimeoutError):
                        raise RuntimeError(f"tách người treo: {ex5}") from None
                    else:
                        with _KHOA:
                            _SESS.pop(pv5, None)
            if a5 is None:
                raise RuntimeError("512 không chạy được")
            a5 = cv2.resize(a5, (W, H), interpolation=cv2.INTER_LINEAR)
            k = max(3, int(round(min(W, H) / 120))) | 1
            loi = cv2.erode((a5 >= 0.9).astype(np.uint8), np.ones((k, k), np.uint8)) > 0
            nen = cv2.erode((a5 <= 0.05).astype(np.uint8), np.ones((k, k), np.uint8)) > 0
            al = np.where(loi, np.maximum(al, a5), np.where(nen, np.minimum(al, a5), al))
        except Exception as ex:
            chung.log(None, f"tach_anh: bù lõi 512 lỗi ({str(ex)[:80]}) — dùng bản 1024")
    dan = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    r = max(2, int(round(4 * min(W, H) / 720)))
    return np.clip(guided(dan, al, r, 5e-4), 0.0, 1.0).astype(np.float32)


if __name__ == "__main__":
    import json
    if len(sys.argv) > 1 and sys.argv[1] == "--ranh":   # tiến trình con: --ranh du_an proxy a b provider batch ref
        _, _, da, px, a, b, pv, bt, rf = sys.argv[:9]
        # 1.2.24 (B4): cha báo ưu tiên (đối số 10; bản cũ không có → thấp như trước). Trước đây con LUÔN tự hạ ưu tiên luồng chính +
        # hậu kỳ + ffmpeg đọc/ghi kể cả lúc DỰNG (cha gọi uu_tien_thap=False) → bị vẽ chữ / x264 giành CPU: 4–5 s/khung (đo 18/11)
        uu = (sys.argv[9] != "0") if len(sys.argv) > 9 else True
        kq = {}
        try:
            d = _tao_ranh_trong(da, px, float(a) if a else None, float(b) if b else None, uu_tien_thap=uu, provider=pv or None,
                                batch=int(bt) if bt else None, ref=int(rf) if rf else None, do_toc_do=kq)
        except Exception as ex:
            lg = _phan_loai(ex, os.path.join(da, "cache"), pv or None)     # T3-01: báo cha lỗi GỐC đã phân loại (không để cha đoán là TREO)
            print(f"LOI {lg}", flush=True)
            print("@@LOI " + json.dumps({"loai": lg.loai, "thong_bao": str(lg)}, ensure_ascii=False), flush=True)
            sys.exit(2)
        print("@@KQ " + json.dumps({"duong": d, "toc_do": kq}, ensure_ascii=False), flush=True)
        sys.exit(0)
    da, px = sys.argv[1], sys.argv[2]
    a = float(sys.argv[3]) if len(sys.argv) > 3 else None
    b = float(sys.argv[4]) if len(sys.argv) > 4 else None
    kq = {}
    print(tao_ranh(da, px, a, b, do_toc_do=kq), kq)
