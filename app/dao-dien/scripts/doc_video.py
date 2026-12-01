#!/usr/bin/env python3
"""Đọc một file video cho Agent Đạo Diễn GenOS.

Cách dùng:
    python3 doc_video.py "<video.mp4>" [--out "<thư mục>"] [--so-khung 12]

Không ghi --out thì tự lưu vào thư mục tạm (in ra đường dẫn ở cuối).

Xuất ra trong thư mục --out:
    khung_hinh.png  lưới khung hình rải đều cả video, có mốc giây
    mo_dau.png      4 khung hình ở giây 0, 1, 2, 3 (để chấm hook)
    thong_so.json   độ dài, kích thước, dọc/ngang, fps, có tiếng không,
                    số lần chuyển cảnh, độ dài cảnh trung bình, độ sáng, cảnh báo

Tự chọn cách đọc video, theo thứ tự:
    1. ffmpeg có sẵn trên máy
    2. gói imageio-ffmpeg (ffmpeg đi kèm)
    3. OpenCV (cv2)
    4. tự cài imageio-ffmpeg bằng pip rồi thử lại (nếu máy có mạng)
Cần Pillow (thiếu thì tự cài).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.normpath(os.path.join(HERE, "..", "assets", "fonts", "BeVietnamPro-SemiBold.ttf"))


def pip_install(pkg):
    """Thử cài gói Python còn thiếu. Trả về True nếu cài được."""
    for extra in ([], ["--user"], ["--break-system-packages"]):
        try:
            r = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", pkg] + extra,
                               capture_output=True, text=True, timeout=180)
            if r.returncode == 0:
                return True
        except Exception:
            return False
    return False


try:
    from PIL import Image, ImageDraw, ImageFont, ImageStat
except ImportError:  # pragma: no cover
    if pip_install("pillow"):
        from PIL import Image, ImageDraw, ImageFont, ImageStat  # noqa: E402
    else:
        sys.exit("Thiếu thư viện Pillow và không tự cài được. Chạy: pip install pillow")


# ---------------------------------------------------------------- ffmpeg

def find_ffmpeg():
    p = shutil.which("ffmpeg")
    if p:
        return p
    try:
        import imageio_ffmpeg  # type: ignore

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout, r.stderr


class FFmpegReader:
    ten = "ffmpeg"

    def __init__(self, ff, path):
        self.ff, self.path = ff, path

    def probe(self):
        _, _, err = run([self.ff, "-hide_banner", "-i", self.path])
        info = {"duration_s": None, "width": None, "height": None, "fps": None, "has_audio": False, "rotation": 0}
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err)
        if m:
            h, mi, s = m.groups()
            info["duration_s"] = round(int(h) * 3600 + int(mi) * 60 + float(s), 2)
        for line in err.splitlines():
            if "Video:" in line and info["width"] is None:
                mm = re.search(r",\s*(\d{2,5})x(\d{2,5})", line)
                if mm:
                    info["width"], info["height"] = int(mm.group(1)), int(mm.group(2))
                mf = re.search(r"(\d+(?:\.\d+)?)\s*fps", line)
                if mf:
                    info["fps"] = float(mf.group(1))
            if "Audio:" in line:
                info["has_audio"] = True
        mr = re.search(r"rotation of\s*(-?\d+(?:\.\d+)?)", err) or re.search(r"rotate\s*:\s*(-?\d+)", err)
        if mr:
            info["rotation"] = int(float(mr.group(1)))
        if info["rotation"] % 180 != 0 and info["width"]:
            info["width"], info["height"] = info["height"], info["width"]
        return info

    def grab(self, t, out, width=360):
        run([self.ff, "-hide_banner", "-loglevel", "error", "-ss", f"{max(t, 0):.2f}", "-i", self.path,
             "-frames:v", "1", "-vf", f"scale={width}:-2", "-y", out])
        return os.path.exists(out) and os.path.getsize(out) > 0

    def scene_changes(self, dur, thr=0.3):
        vf = f"scale=160:-2,select='gt(scene\\,{thr})',showinfo"
        _, _, err = run([self.ff, "-hide_banner", "-i", self.path, "-an", "-vf", vf, "-f", "null", "-"])
        return [round(float(x), 2) for x in re.findall(r"pts_time:(\d+(?:\.\d+)?)", err)]

    def close(self):
        pass


# ---------------------------------------------------------------- OpenCV

class CV2Reader:
    ten = "opencv"

    def __init__(self, cv2, path):
        self.cv2, self.path = cv2, path
        self.cap = cv2.VideoCapture(path)
        if not self.cap.isOpened():
            raise RuntimeError("OpenCV không mở được file")

    def _read_at(self, t):
        cv2 = self.cv2
        self.cap.set(cv2.CAP_PROP_POS_MSEC, max(t, 0) * 1000.0)
        ok, frame = self.cap.read()
        if not ok or frame is None:
            return None
        return Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))

    def probe(self):
        cv2 = self.cv2
        fps = self.cap.get(cv2.CAP_PROP_FPS) or 0
        n = self.cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
        dur = round(n / fps, 2) if fps > 0 and n > 0 else None
        first = self._read_at(0)
        if first is not None:
            w, h = first.size  # kích thước thật sau khi xoay
        else:
            w, h = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        return {"duration_s": dur, "width": w or None, "height": h or None,
                "fps": round(fps, 2) if fps else None, "has_audio": None, "rotation": 0}

    def grab(self, t, out, width=360):
        im = self._read_at(t)
        if im is None:
            return False
        im = im.convert("RGB")
        im = im.resize((width, max(2, int(im.height * width / im.width))))
        im.save(out, "JPEG", quality=88)
        return True

    def scene_changes(self, dur, thr=0.3):
        """Đọc lần lượt ~5 khung/giây, so độ khác nhau giữa 2 khung liền kề."""
        import numpy as np  # có sẵn khi có cv2

        cv2 = self.cv2
        cap = cv2.VideoCapture(self.path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        step = max(1, int(round(fps / 5)))
        limit = int(fps * min(dur or 300, 300))
        prev, cuts, i = None, [], 0
        while i < limit:
            ok = cap.grab()
            if not ok:
                break
            if i % step == 0:
                ok, fr = cap.retrieve()
                if not ok:
                    break
                g = cv2.cvtColor(cv2.resize(fr, (64, 64)), cv2.COLOR_BGR2GRAY).astype("float32")
                if prev is not None:
                    diff = float(np.mean(np.abs(g - prev))) / 255.0
                    if diff > thr * 0.6:
                        t = round(i / fps, 2)
                        if not cuts or t - cuts[-1] > 0.5:
                            cuts.append(t)
                prev = g
            i += 1
        cap.release()
        return cuts

    def close(self):
        try:
            self.cap.release()
        except Exception:
            pass


def open_reader(path):
    ff = find_ffmpeg()
    if ff:
        return FFmpegReader(ff, path)
    try:
        import cv2  # type: ignore

        return CV2Reader(cv2, path)
    except Exception:
        pass
    # Cuối cùng: thử tự cài ffmpeg đi kèm gói imageio-ffmpeg
    if pip_install("imageio-ffmpeg"):
        ff = find_ffmpeg()
        if ff:
            return FFmpegReader(ff, path)
    return None


# ---------------------------------------------------------------- vẽ lưới

def label_font(size):
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:
        return ImageFont.load_default()


def sheet(frames, cols, out, title):
    imgs = [(t, Image.open(p).convert("RGB")) for t, p in frames]
    if not imgs:
        return None
    tw = max(im.width for _, im in imgs)
    th = max(im.height for _, im in imgs)
    lab = 40
    rows = (len(imgs) + cols - 1) // cols
    head = 56
    gap = 12
    W = cols * tw + (cols + 1) * gap
    H = head + rows * (th + lab) + (rows + 1) * gap
    canvas = Image.new("RGB", (W, H), (23, 22, 28))
    d = ImageDraw.Draw(canvas)
    f_t = label_font(26)
    f_l = label_font(24)
    d.text((gap, 14), title, font=f_t, fill=(242, 138, 30))
    for i, (t, im) in enumerate(imgs):
        r, c = divmod(i, cols)
        x = gap + c * (tw + gap)
        y = head + gap + r * (th + lab + gap)
        canvas.paste(im, (x, y))
        mm, ss = divmod(t, 60)
        d.text((x + 6, y + im.height + 6), f"{int(mm)}:{ss:04.1f}", font=f_l, fill=(255, 255, 255))
    canvas.save(out, "PNG", optimize=True)
    return out


def nghe_loi(video, out_dir, dur, toi_da_giay=600):
    """1.4.2 (4.5): nghe lời trong clip bằng bộ nghe chữ của Studio (v3/doc/loi.nhan — Whisper, dùng lại daemon đã nạp model nếu có).
    → {"loi_noi": chữ (≤ 6000 ký tự), "tep_loi": đường loi.txt, "loi_cau": [[giây, câu]…]} hoặc {"loi_noi_loi": lý do}"""
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        v3 = os.path.join(os.path.dirname(os.path.dirname(here)), "v3")
        if v3 not in sys.path:
            sys.path.insert(0, v3)
        import chung
        from doc import loi as L
        du_an = os.path.join(out_dir, "_nghe")
        os.makedirs(os.path.join(du_an, "doc"), exist_ok=True)
        wav = os.path.join(du_an, "am16.wav")
        r = subprocess.run([chung.duong("ffmpeg"), "-nostdin", "-v", "error", "-y", "-i", video, "-t", str(min(dur, toi_da_giay)), "-vn", "-ac", "1",
                            "-ar", "16000", "-c:a", "pcm_s16le", wav], capture_output=True, timeout=600)
        if r.returncode != 0 or not os.path.isfile(wav):
            return {"loi_noi_loi": "không tách được tiếng"}
        p = L.nhan(du_an, wav, "vi")
        d = json.load(open(p, encoding="utf-8"))
        cau = [[round(float(c.get("a", 0)), 1), str(c.get("txt") or c.get("w") or "").strip()] for c in d.get("cau") or [] if str(c.get("txt") or "").strip()]
        chu = " ".join(x[1] for x in cau) or " ".join(str(w.get("w") or "") for w in d.get("tu") or [])
        tl = os.path.join(out_dir, "loi.txt")
        with open(tl, "w", encoding="utf-8") as fh:
            fh.write("\n".join(f"[{t:>6.1f}s] {c}" for t, c in cau) or chu)
        return {"loi_noi": chu[:6000] + ("…" if len(chu) > 6000 else ""), "tep_loi": tl, "loi_cau": cau[:80]}
    except Exception as e:
        return {"loi_noi_loi": f"chưa nghe được lời ({type(e).__name__}: {str(e)[:120]}) — nhờ người dùng ghi vài ý chính"}


def default_out(video):
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", os.path.splitext(os.path.basename(video))[0])[:40] or "video"
    return os.path.join(tempfile.gettempdir(), "agent_dao_dien", f"doc_{stem}")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Đọc video: khung hình + thông số")
    ap.add_argument("video")
    ap.add_argument("--out", help="thư mục lưu kết quả (bỏ trống thì tự chọn thư mục tạm)")
    ap.add_argument("--so-khung", type=int, default=12)
    ap.add_argument("--khong-nghe", action="store_true", help="bỏ bước nghe lời (nhanh hơn)")
    a = ap.parse_args()

    if not os.path.exists(a.video):
        sys.exit(f"Không thấy file video: {a.video}")
    out_dir = a.out or default_out(a.video)
    reader = open_reader(a.video)
    if reader is None:
        sys.exit("Máy này chưa đọc được video (không có ffmpeg, OpenCV, và không tự cài được). "
                 "Hãy nhờ người dùng gửi 4-6 ảnh chụp màn hình các đoạn chính của video.")
    os.makedirs(out_dir, exist_ok=True)
    tmp = os.path.join(out_dir, "_khung")
    os.makedirs(tmp, exist_ok=True)

    info = reader.probe()
    dur = info["duration_s"] or 0
    if dur <= 0:
        sys.exit("Không đọc được độ dài video (file hỏng hoặc không phải video). Nhờ người dùng gửi lại file hoặc ảnh chụp màn hình.")

    n = max(4, min(a.so_khung, 24))
    times = [dur * (i + 0.5) / n for i in range(n)]
    frames = []
    for i, t in enumerate(times):
        p = os.path.join(tmp, f"k{i:02d}.jpg")
        if reader.grab(t, p):
            frames.append((t, p))
    hook = []
    for i, t in enumerate([0.0, 1.0, 2.0, 3.0]):
        if t < dur:
            p = os.path.join(tmp, f"h{i}.jpg")
            if reader.grab(t + (0.05 if t == 0 else 0), p):
                hook.append((t, p))

    w, h = info["width"] or 0, info["height"] or 0
    orient = "dọc" if h > w else "ngang" if w > h else "vuông"
    cols = 4 if orient == "dọc" else 3
    sheet(frames, cols, os.path.join(out_dir, "khung_hinh.png"), f"Khung hình · {os.path.basename(a.video)} · {dur:.1f}s")
    sheet(hook, 4, os.path.join(out_dir, "mo_dau.png"), "3 giây đầu (chấm hook)")

    try:
        cuts = reader.scene_changes(dur)
    except Exception:
        cuts = []
    reader.close()
    n_scenes = len(cuts) + 1
    avg_shot = round(dur / n_scenes, 2)

    # Mỗi khung: độ sáng, có phải màu trơn không, có giống hình đồ hoạ không
    # (ít màu: sọc màu thử, màn hình, ảnh chữ trên nền trơn) thay vì cảnh quay camera.
    lum, flat, graphic, flat_flags = [], 0, 0, []
    for _, p in frames:
        try:
            im = Image.open(p).convert("RGB")
            st = ImageStat.Stat(im.convert("L"))
            lum.append(st.mean[0])
            is_flat = st.stddev[0] < 8
            sm = im.resize((64, 64))
            counts = {}
            for r, g, b in (sm.get_flattened_data() if hasattr(sm, "get_flattened_data") else sm.getdata()):
                k = (r >> 4, g >> 4, b >> 4)
                counts[k] = counts.get(k, 0) + 1
            top8 = sum(sorted(counts.values(), reverse=True)[:8]) / 4096.0
            flat += is_flat
            graphic += (is_flat or top8 >= 0.8)
            flat_flags.append(is_flat)
        except Exception:
            flat_flags.append(False)
    bright = round(sum(lum) / len(lum), 1) if lum else None

    # Đoạn liền nhau chỉ một màu trơn dài từ 2,5 giây
    step_s = dur / max(len(times), 1)
    flat_runs, run_start = [], None
    for i, f in enumerate(flat_flags + [False]):
        if f and run_start is None:
            run_start = i
        elif not f and run_start is not None:
            if i - run_start >= 2 and (i - run_start) * step_s >= 2.5:
                flat_runs.append((round(run_start * step_s, 1), round(min(i * step_s, dur), 1)))
            run_start = None
    suspicious = bool(frames) and graphic >= max(2, (len(frames) + 1) // 2)

    warn = []
    if suspicious:
        warn.append(f"{graphic}/{len(frames)} khung hình trông như hình đồ hoạ, sọc màu thử, màn hình hoặc màu trơn, không giống cảnh quay thật: có thể gửi nhầm file. Xem ảnh khung hình trước khi đề xuất.")
    for a0, a1 in flat_runs:
        warn.append(f"Đoạn {a0}-{a1}s chỉ là một màu trơn (màn đen, màn trống hoặc màn màu): nên cắt bỏ.")
    if orient != "dọc":
        warn.append("Video không phải khung dọc 9:16: nên cắt về dọc cho TikTok/Reels/Shorts.")
    if min(w, h) and min(w, h) < 720:
        warn.append(f"Độ phân giải thấp ({w}x{h}): nên quay 1080p.")
    elif min(w, h) and min(w, h) < 1080:
        warn.append(f"Độ phân giải {w}x{h}: dùng được, quay 1080p sẽ nét hơn.")
    if info["has_audio"] is False:
        warn.append("Video không có tiếng.")
    elif info["has_audio"] is None:
        warn.append("Không kiểm tra được video có tiếng hay không (máy đọc video bằng OpenCV).")
    if bright is not None and bright < 70:
        warn.append("Hình khá tối: thêm ánh sáng phía trước người hoặc sản phẩm.")
    if bright is not None and bright > 200:
        warn.append("Hình dễ bị cháy sáng: giảm sáng hoặc tránh ngược nắng.")
    if dur > 90:
        warn.append("Video dài trên 90 giây: với video ngắn nên rút còn 20-60 giây.")
    if avg_shot > 6 and dur > 15:
        warn.append(f"Mỗi cảnh trung bình {avg_shot}s: nhịp chậm, cân nhắc cắt 2-4 giây/cảnh.")

    result = {
        "file": os.path.basename(a.video),
        "do_dai_giay": dur,
        "kich_thuoc": f"{w}x{h}",
        "khung": orient,
        "fps": info["fps"],
        "co_tieng": info["has_audio"],
        "so_lan_chuyen_canh": len(cuts),
        "so_canh_uoc_tinh": n_scenes,
        "do_dai_canh_tb_giay": avg_shot,
        "moc_chuyen_canh_giay": cuts[:40],
        "do_sang_tb_0_255": bright,
        "nghi_khong_phai_canh_quay": suspicious,
        "canh_bao": warn,
        "cach_doc": reader.ten,
        "thu_muc": out_dir,
        "anh_khung_hinh": os.path.join(out_dir, "khung_hinh.png"),
        "anh_mo_dau": os.path.join(out_dir, "mo_dau.png"),
    }
    if info.get("has_audio") and not a.khong_nghe:
        result.update(nghe_loi(a.video, out_dir, dur))           # 1.4.2 (4.5): lời nói trong clip (Whisper của Studio)
    with open(os.path.join(out_dir, "thong_so.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    shutil.rmtree(tmp, ignore_errors=True)

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
