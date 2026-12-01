# -*- coding: utf-8 -*-
"""Đọc khung rawvideo qua ống ffmpeg CÓ CANH (1.2.23, T3-04) — dùng chung cho doc/mat.py (và mẫu cho alpha/broll).
- Luồng riêng đọc ống: ffmpeg không nhả khung mới trong `im_toi_da` giây (thời gian bên gọi xử lý khung KHÔNG tính) → giết, báo treo.
- stderr được giữ đuôi (không vứt DEVNULL), lấy mã thoát, đếm khung.
- `kiem(so_mong)` sau khi đọc: treo / mã ≠ 0 / 0 khung / thiếu > 3 % (+2) so với số khung mong đợi → LoiDocOng (câu tiếng Việt).
Kết quả cụt không bao giờ được coi là trọn → nơi gọi không ghi cache từ dữ liệu cụt."""
import os, queue, subprocess, threading, time

import chung


class LoiDocOng(RuntimeError):
    """đọc khung qua ống ffmpeg hỏng: treo / mã ≠ 0 / cụt"""


def im_toi_da():
    """giây 'không có khung mới' coi là treo — cùng nguồn với chung.chay_ffmpeg / doc.broll:
    env STUDIO_FFMPEG_IM_TOI_DA → cau-hinh ffmpeg_im_toi_da_giay → 300 (≥ 30)"""
    try:
        v = float(os.environ.get("STUDIO_FFMPEG_IM_TOI_DA") or chung.cau_hinh().get("ffmpeg_im_toi_da_giay") or 300)
    except (TypeError, ValueError):
        v = 300.0
    return max(30.0, v)


def so_khung_mong(info, fps_ra, tu=0.0, den=None):
    """số khung mong đợi khi đọc [tu, den] ở fps_ra: theo thời lượng HÌNH (nb_frames/fps khi container ghi — tệp có tiếng dài hơn hình
    không bị coi là cụt; tệp cụt thật vẫn mang nb_frames đầy đủ trong header). info thiếu → 0 (không so)."""
    try:
        dur = float((info or {}).get("dur") or 0)
        if dur <= 0:
            return 0.0
        nb, fps = int((info or {}).get("nb_frames") or 0), float((info or {}).get("fps") or 0)
        if nb > 0 and fps > 0:
            dur = min(dur, nb / fps)
        b = dur if den is None else min(dur, float(den))
        return max(0.0, (b - max(0.0, float(tu or 0))) * float(fps_ra))
    except (TypeError, ValueError):
        return 0.0


class DocOng:
    """for buf in DocOng(cmd, kich): … — mỗi buf đúng `kich` byte. Sau vòng lặp: .so_khung, .ma, .err, .treo (giây | None).
    Bên gọi thoát vòng sớm (break / lỗi) → tiến trình bị giết (close())."""

    def __init__(self, cmd, kich, im_toi_da_giay=None, uu_tien_thap=False):
        self.cmd, self.kich = [str(c) for c in cmd], int(kich)
        self.im = float(im_toi_da_giay or im_toi_da())
        self.uu_tien_thap = uu_tien_thap
        self.so_khung, self.ma, self.err, self.treo = 0, None, "", None
        self._pr = None
        self._xong = False

    def __iter__(self):
        flags = getattr(chung, "_NO_WINDOW", 0x08000000 if os.name == "nt" else 0)
        if self.uu_tien_thap and os.name == "nt":
            flags |= 0x00004000
        try:
            pr_ = subprocess.Popen(self.cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, creationflags=flags)
        except OSError as ex:
            self.ma, self.err, self._xong = 127, f"{type(ex).__name__}: {ex}", True
            return
        self._pr = pr_
        hang = queue.Queue(maxsize=4)
        st = {"cho_tu": time.time(), "dung": False}
        err = []

        def _doc_err():
            try:
                for d in pr_.stderr:
                    err.append(d)
                    if len(err) > 200:
                        del err[:100]
            except Exception as ex:                       # ống đóng khi tắt ffmpeg — ghi lại, không bỏ im
                err.append(f"(đọc stderr dừng: {ex})".encode("utf-8"))

        def _doc_out():
            try:
                while not st["dung"]:
                    st["cho_tu"] = time.time()
                    buf = pr_.stdout.read(self.kich)
                    st["cho_tu"] = None
                    if len(buf) < self.kich:
                        break
                    while not st["dung"]:                 # put có hạn: bên gọi đã thôi đọc → không kẹt
                        try:
                            hang.put(buf, timeout=0.5)
                            break
                        except queue.Full:
                            continue
            except Exception as ex:
                err.append(f"(đọc khung dừng: {ex})".encode("utf-8"))
            finally:
                st["cho_tu"] = None
                try:
                    hang.put(None, timeout=5)
                except queue.Full:
                    pass
        t_err = threading.Thread(target=_doc_err, daemon=True); t_err.start()
        t_out = threading.Thread(target=_doc_out, daemon=True); t_out.start()
        hoan_tat = False
        try:
            while True:
                try:
                    buf = hang.get(timeout=0.5)
                except queue.Empty:
                    c = st["cho_tu"]
                    if c is not None and time.time() - c > self.im:
                        self.treo = int(time.time() - c)
                        break
                    if not t_out.is_alive() and hang.empty():
                        break
                    continue
                if buf is None:
                    break
                self.so_khung += 1
                yield buf
            hoan_tat = self.treo is None
        finally:
            st["dung"] = True
            if not hoan_tat:
                try:
                    pr_.kill()                            # treo / bên gọi thoát sớm → giết, không để ffmpeg chạy mồ côi
                except Exception:
                    pass
            else:
                try:
                    pr_.wait(timeout=60)                  # đã EOF — ffmpeg thoát ngay; không thoát trong 60 s thì giết
                except subprocess.TimeoutExpired:
                    self.treo = 60
                    try:
                        pr_.kill()
                    except Exception:
                        pass
            try:
                pr_.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
            while True:
                try:
                    hang.get_nowait()
                except queue.Empty:
                    break
            t_out.join(timeout=5); t_err.join(timeout=5)
            for f in (pr_.stdout, pr_.stderr):
                try:
                    f.close()
                except Exception:
                    pass
            self.ma = pr_.returncode
            self.err = b"".join(e if isinstance(e, bytes) else str(e).encode() for e in err).decode("utf-8", "replace")[-800:]
            self._xong = True

    def ly_do_hong(self, so_mong=0.0):
        """câu lỗi (tiếng Việt) hoặc None khi lượt đọc trọn vẹn"""
        if self.treo is not None:
            return f"giải mã đứng im {self.treo} s không ra khung (treo) — đã tắt"
        if self.ma not in (0, None):
            return f"ffmpeg lỗi mã {self.ma}: {self.err.strip()[-300:] or '(không có thông báo)'}"
        if self.so_khung == 0:
            return "không giải mã được khung nào" + (f" ({self.err.strip()[-200:]})" if self.err.strip() else "")
        if so_mong and self.so_khung < so_mong * 0.97 - 2:
            return (f"chỉ đọc được {self.so_khung}/{int(round(so_mong))} khung — tệp hỏng phần đuôi, ổ bị rút hoặc giải mã chết giữa chừng"
                    + (f" ({self.err.strip().splitlines()[-1][:160]})" if self.err.strip() else ""))
        return None

    def kiem(self, so_mong=0.0, ten=""):
        """ném LoiDocOng khi lượt đọc không trọn vẹn"""
        ly = self.ly_do_hong(so_mong)
        if ly:
            raise LoiDocOng((f"`{ten}`: " if ten else "") + ly)
