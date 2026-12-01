#!/usr/bin/env python3
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
"""LÀM ĐẸP THEO MẶT (1.4.2 — anh: «chưa có bộ làm đẹp chuẩn: da, filter, thon mặt, môi hồng»; «chỉ làm mịn khi khách bật»).

Mặc định TẮT: chỉ chạy khi mau_video.lam_dep có giá trị (khách bật ở Bàn dựng / Trình chỉnh sửa, hoặc AI đặt khi CHÍNH KHÁCH yêu cầu).
Mức do AI chọn theo yêu cầu + khung hình; khách chỉnh bằng thanh trượt. Máy không có bộ mức đặt sẵn.

  lam_dep = {muot 0..1 (mịn da), sang_da 0..1 (sáng da), moi 0..1 (môi hồng), thon 0..1 (thon mặt)}

Cách làm (một lượt trước khi dựng, cho mỗi nguồn CHÍNH có người):
  1. Giải mã nguồn (đúng lọc màu vào của Studio: HDR → SDR…) về fps / cỡ dựng.
  2. Điểm mặt 468 điểm (MediaPipe FaceMesh) trên ảnh nhỏ, LÀM MƯỢT theo thời gian (không rung viền); khung mất mặt → hiệu ứng giảm dần về 0.
  3. Mặt nạ DA = viền mặt − mắt − mày − môi, nhân mặt nạ màu da (YCrCb) để không lan ra tóc / nền; mép mềm theo cỡ mặt.
     Mịn da = lọc song phương (giữ cạnh mắt, tóc) trộn TRONG mặt nạ; sáng da = nâng sáng nhẹ trong mặt nạ.
  4. Môi hồng = mặt nạ môi (viền ngoài − viền trong), mép mềm, đẩy màu về hồng trong mặt nạ.
  5. Thon mặt = trường dịch chuyển mượt kéo đường hàm/má vào trong (dịch ≤ 4 % bề ngang mặt ở mức 1), cv2.remap — chỉ vùng quanh hàm, nền thẳng
     ngoài mặt không đổi.
  6. Mã hoá lại (NVENC nếu có, không thì x264 chất lượng cao) + giữ nguyên tiếng → tệp nguồn mới thay nguồn gốc trong lần dựng (cache theo băm).
Thiếu mediapipe → co_the() False: chỉ còn mịn / sáng TOÀN KHUNG kiểu cũ (ghep.bo_loc_mau), môi / thon bỏ qua và báo may_sua.
"""
import hashlib, json, os, subprocess, sys, time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
if V3 not in sys.path:
    sys.path.insert(0, V3)
import chung  # noqa: E402

# chỉ số điểm FaceMesh (bộ chuẩn của MediaPipe)
VIEN_MAT = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132,
            93, 234, 127, 162, 21, 54, 103, 67, 109]
MAT_TRAI = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]
MAT_PHAI = [362, 382, 381, 380, 374, 373, 390, 249, 263, 466, 388, 387, 386, 385, 384, 398]
MAY_TRAI = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46]
MAY_PHAI = [300, 293, 334, 296, 336, 285, 295, 282, 283, 276]
MOI_NGOAI = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185]
MOI_TRONG = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 415, 310, 311, 312, 13, 82, 81, 80, 191]
HAM = [234, 93, 132, 58, 172, 136, 150, 149, 176, 148, 152, 377, 400, 378, 379, 365, 397, 288, 361, 323, 454]   # má trái → cằm → má phải
MUI = 1                                                         # đỉnh mũi — trục giữa mặt


def co_the():
    """máy có bộ điểm mặt (mediapipe + opencv) không"""
    try:
        import cv2  # noqa: F401
        import mediapipe  # noqa: F401
        return True
    except Exception:
        return False


def chuan(ld):
    """lam_dep {muot, sang_da, moi, thon} → dict số 0..1 (bỏ khoá 0)"""
    ra = {}
    for k in ("muot", "sang_da", "moi", "thon"):
        try:
            v = max(0.0, min(1.0, float((ld or {}).get(k) or 0)))
        except (TypeError, ValueError):
            v = 0.0
        if v > 0.001:
            ra[k] = round(v, 3)
    return ra


def can_lam(ld):
    """cần lượt làm đẹp THEO MẶT (có môi / thon, hoặc mịn / sáng mà máy làm được theo mặt nạ)"""
    c = chuan(ld)
    return bool(c) and co_the()


def _poly(pts, ids):
    return np.array([pts[i] for i in ids], np.int32)


def _mat_na(shape, pts, mat_w):
    """(mặt nạ da 0..1, mặt nạ môi 0..1) float32 cỡ khung"""
    import cv2
    h, w = shape[:2]
    da = np.zeros((h, w), np.uint8)
    cv2.fillPoly(da, [_poly(pts, VIEN_MAT)], 255)
    for ids in (MAT_TRAI, MAT_PHAI, MAY_TRAI, MAY_PHAI, MOI_NGOAI):
        cv2.fillPoly(da, [_poly(pts, ids)], 0)
    moi = np.zeros((h, w), np.uint8)
    cv2.fillPoly(moi, [_poly(pts, MOI_NGOAI)], 255)
    cv2.fillPoly(moi, [_poly(pts, MOI_TRONG)], 0)
    k = max(3, int(mat_w * 0.06) | 1)
    da = cv2.GaussianBlur(da, (k, k), 0).astype(np.float32) / 255.0
    km = max(3, int(mat_w * 0.02) | 1)
    moi = cv2.GaussianBlur(moi, (km, km), 0).astype(np.float32) / 255.0
    return da, moi


def _mau_da(frame):
    """mặt nạ màu da (YCrCb), mềm — để mịn da không lan ra tóc, lông mày còn sót, nền"""
    import cv2
    ycc = cv2.cvtColor(frame, cv2.COLOR_BGR2YCrCb)
    cr, cb = ycc[..., 1].astype(np.float32), ycc[..., 2].astype(np.float32)
    m = np.clip(1.0 - (np.abs(cr - 150) / 25.0) ** 2 - (np.abs(cb - 110) / 30.0) ** 2, 0, 1)
    return cv2.GaussianBlur(m, (9, 9), 0)


def _truong_thon(shape, pts, muc, mat_w):
    """map_x, map_y cho cv2.remap: điểm hàm/má dịch vào trục giữa mặt, trường mượt (RBF Gauss) — 0 xa mặt"""
    import cv2
    h, w = shape[:2]
    s = 8                                                    # tính trên lưới thô rồi phóng (nhanh, mượt sẵn)
    gh, gw = h // s + 1, w // s + 1
    gy, gx = np.mgrid[0:gh, 0:gw].astype(np.float32) * s
    dx = np.zeros((gh, gw), np.float32)
    dy = np.zeros((gh, gw), np.float32)
    cx = pts[MUI][0]
    sig = mat_w * 0.18
    for i in HAM:
        px, py = pts[i]
        d = (cx - px) * 0.04 * muc * 2.2                     # kéo vào trong, tối đa ~4–9 % nửa bề ngang mặt
        g = np.exp(-((gx - px) ** 2 + (gy - py) ** 2) / (2 * sig * sig))
        dx += -d * g                                         # remap lấy mẫu NGƯỢC: điểm đích lấy màu từ phía ngoài
    dx = cv2.resize(dx, (w, h), interpolation=cv2.INTER_LINEAR)
    dy = cv2.resize(dy, (w, h), interpolation=cv2.INTER_LINEAR)
    mx, my = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    return mx + dx, my + dy


def xu_ly_khung(frame, pts, mat_w, tham, he_so=1.0):
    """một khung BGR + điểm mặt (pixel) → khung đã làm đẹp. he_so 0..1 = độ mạnh hiện tại (giảm dần khi mất mặt)."""
    import cv2
    if pts is None or he_so <= 0.001:
        return frame
    out = frame
    if tham.get("thon"):
        mx, my = _truong_thon(frame.shape, pts, tham["thon"] * he_so, mat_w)
        out = cv2.remap(out, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    da, moi = _mat_na(out.shape, pts, mat_w)
    if tham.get("muot") or tham.get("sang_da"):
        m = (da * _mau_da(out))[..., None]
        f = out.astype(np.float32)
        if tham.get("muot"):
            mu = tham["muot"] * he_so
            bil = cv2.bilateralFilter(out, 9, 25 + 45 * mu, 7).astype(np.float32)
            f = f * (1 - m * mu) + bil * (m * mu)
        if tham.get("sang_da"):
            sa = tham["sang_da"] * he_so
            f = f + m * (sa * 22.0) * np.array([0.9, 1.0, 1.05], np.float32)      # sáng + hồng rất nhẹ (BGR)
        out = np.clip(f, 0, 255).astype(np.uint8)
    if tham.get("moi"):
        a = (moi * tham["moi"] * he_so * 0.55)[..., None]
        f = out.astype(np.float32)
        hong = f * 0.55 + np.array([150, 110, 235], np.float32) * 0.45           # BGR hồng
        out = np.clip(f * (1 - a) + hong * a, 0, 255).astype(np.uint8)
    return out


class DoMat:
    """FaceMesh + làm mượt điểm theo thời gian (EMA), mất mặt → giữ điểm cũ và giảm độ mạnh dần"""
    def __init__(self):
        import mediapipe as mp
        self.fm = mp.solutions.face_mesh.FaceMesh(static_image_mode=False, max_num_faces=1, refine_landmarks=False,
                                                  min_detection_confidence=0.5, min_tracking_confidence=0.5)
        self.pts, self.he_so = None, 0.0

    def cap(self, frame):
        import cv2
        h, w = frame.shape[:2]
        tl = 540.0 / max(w, h) if max(w, h) > 540 else 1.0
        nho = cv2.resize(frame, (int(w * tl), int(h * tl))) if tl < 1 else frame
        r = self.fm.process(cv2.cvtColor(nho, cv2.COLOR_BGR2RGB))
        if r.multi_face_landmarks:
            moi = np.array([[p.x * w, p.y * h] for p in r.multi_face_landmarks[0].landmark], np.float32)
            self.pts = moi if self.pts is None else self.pts * 0.45 + moi * 0.55
            self.he_so = min(1.0, self.he_so + 0.25)
        else:
            self.he_so = max(0.0, self.he_so - 0.15)
        if self.pts is None:
            return None, 0.0, 0.0
        x0, x1 = float(self.pts[:, 0].min()), float(self.pts[:, 0].max())
        return self.pts, max(1.0, x1 - x0), self.he_so


def tao_ban_dep(src, ra, tham, fps=30.0, cao=1920, loc_mau="", log=None, enc=None):
    """nguồn → bản đã làm đẹp (cache: tệp `ra` đã có thì dùng lại). → đường tệp | None (không làm được)"""
    import cv2
    if os.path.isfile(ra) and os.path.getsize(ra) > 1000:
        return ra
    info = chung.ffprobe(src) or {}
    w0, h0 = int(info.get("w") or 1080), int(info.get("h") or 1920)
    tl = min(1.0, float(cao) / max(1, max(w0, h0) if h0 >= w0 else min(w0, h0)))
    W, H = max(2, int(w0 * tl) // 2 * 2), max(2, int(h0 * tl) // 2 * 2)
    ff = chung.duong("ffmpeg")
    vf = ",".join(x for x in (loc_mau, f"fps={fps:g}", f"scale={W}:{H}:flags=bicubic") if x)
    cf = 0x08000000 if os.name == "nt" else 0
    doc = subprocess.Popen([ff, "-nostdin", "-v", "error", "-i", src, "-an", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                           stdout=subprocess.PIPE, creationflags=cf)
    enc = enc or "libx264"
    tam = ra + ".tam.mp4"
    ma_hoa = ["-c:v", enc] + (["-preset", "p5", "-cq", "18"] if "nvenc" in enc else ["-preset", "veryfast", "-crf", "16"])
    ghi = subprocess.Popen([ff, "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", f"{fps:g}", "-i", "-",
                            "-i", src, "-map", "0:v", "-map", "1:a?", *ma_hoa, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                            "-shortest", tam], stdin=subprocess.PIPE, creationflags=cf)
    dm = DoMat()
    n, t0, khung_mat = 0, time.time(), 0
    try:
        bpf = W * H * 3
        while True:
            b = doc.stdout.read(bpf)
            if len(b) < bpf:
                break
            f = np.frombuffer(b, np.uint8).reshape(H, W, 3)
            pts, mat_w, hs = dm.cap(f)
            khung_mat += 1 if hs > 0.5 else 0
            ghi.stdin.write(xu_ly_khung(f, pts, mat_w, tham, hs).tobytes())
            n += 1
        ghi.stdin.close()
        ghi.wait(timeout=600)
        doc.wait(timeout=60)
    except Exception as e:
        for p in (doc, ghi):
            try:
                p.kill()
            except Exception:
                pass
        if log:
            log(f"làm đẹp: lỗi giữa chừng ({type(e).__name__}: {e}) — dựng bằng nguồn gốc")
        return None
    if ghi.returncode != 0 or not os.path.isfile(tam) or n == 0:
        if log:
            log("làm đẹp: mã hoá bản đã làm đẹp hỏng — dựng bằng nguồn gốc")
        return None
    os.replace(tam, ra)
    if log:
        log(f"làm đẹp {json.dumps(tham)}: {n} khung ({khung_mat} khung thấy mặt) trong {time.time() - t0:.0f} s → {os.path.basename(ra)}")
    return ra


def ten_cache(du_an, src, tham, fps, cao):
    h = hashlib.sha256(json.dumps([chung.bam(src), tham, round(float(fps), 3), int(cao), 1], sort_keys=True).encode()).hexdigest()[:16]
    return os.path.join(du_an, "cache", f"lam-dep-{h}.mp4")


def khung_thu(src, t, tham, cao=960, loc_mau=""):
    """MỘT khung (giây t) trước | sau — cho nút «Xem thử làm đẹp» → (ảnh gốc BGR, ảnh đã làm)"""
    import cv2
    ff = chung.duong("ffmpeg")
    vf = ",".join(x for x in (loc_mau, f"scale=-2:{int(cao)}") if x)
    r = subprocess.run([ff, "-nostdin", "-v", "error", "-ss", f"{max(0.0, float(t)):.3f}", "-i", src, "-frames:v", "1", "-vf", vf,
                        "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, timeout=60, creationflags=0x08000000 if os.name == "nt" else 0)
    f = cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR) if r.stdout else None
    if f is None:
        return None, None
    dm = DoMat()
    pts = mat_w = None
    for _ in range(3):                                       # vài lượt cho FaceMesh ổn định
        pts, mat_w, hs = dm.cap(f)
    return f, xu_ly_khung(f, pts, mat_w, tham, 1.0 if pts is not None else 0.0)
