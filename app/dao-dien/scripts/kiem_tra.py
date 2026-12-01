#!/usr/bin/env python3
"""Kiểm tra máy của Claude có chạy đủ công cụ của Agent Đạo Diễn GenOS không.

Cách dùng:
    python3 kiem_tra.py

Chỉ cần chạy khi một script báo lỗi. In ra từng mục và cách xử lý.
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))


def output_dir():
    env = os.environ.get("AGENT_DAO_DIEN_OUT")
    if env:
        try:
            os.makedirs(env, exist_ok=True)
        except OSError:
            pass
    for p in (env, "/mnt/user-data/outputs"):
        if p and os.path.isdir(p) and os.access(p, os.W_OK):
            return p, True
    p = os.path.join(os.getcwd(), "outputs")
    try:
        os.makedirs(p, exist_ok=True)
        return p, os.access(p, os.W_OK)
    except OSError:
        return tempfile.gettempdir(), True


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ok_all = True
    print("Thư mục skill:", ROOT)
    print("Python:", sys.version.split()[0])

    try:
        import PIL  # noqa: F401

        print("[có] Pillow: vẽ được ảnh thẻ")
    except ImportError:
        ok_all = False
        print("[thiếu] Pillow: chạy 'pip install pillow'. Không cài được thì trình bày kết quả bằng thẻ chữ.")

    ff = shutil.which("ffmpeg")
    if not ff:
        try:
            import imageio_ffmpeg  # type: ignore

            ff = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            ff = None
    cv = False
    try:
        import cv2  # type: ignore  # noqa: F401

        cv = True
    except Exception:
        pass
    if ff:
        print("[có] Đọc video bằng ffmpeg:", ff)
    elif cv:
        print("[có] Đọc video bằng OpenCV (không kiểm tra được tiếng)")
    else:
        ok_all = False
        print("[thiếu] Công cụ đọc video: chạy 'pip install imageio-ffmpeg'. "
              "Không cài được thì nhờ người dùng gửi 4-6 ảnh chụp màn hình video.")

    fonts = ["BeVietnamPro-Regular.ttf", "BeVietnamPro-SemiBold.ttf", "BeVietnamPro-Bold.ttf"]
    miss = [f for f in fonts if not os.path.exists(os.path.join(ROOT, "assets", "fonts", f))]
    if miss:
        ok_all = False
        print("[thiếu] Phông chữ:", ", ".join(miss), "(ảnh thẻ sẽ dùng phông thay thế)")
    else:
        print("[có] Phông Be Vietnam Pro")

    phieu = os.path.join(ROOT, "assets", "Phieu-nap-bo-nao-Agent-Dao-Dien-GenOS.docx")
    print("[có] Phiếu Word" if os.path.exists(phieu) else "[thiếu] Phiếu Word: dùng cách nạp nhanh qua chat")

    out, writable = output_dir()
    if writable:
        print("[có] Thư mục lưu file cho người dùng:", out)
    else:
        ok_all = False
        print("[thiếu] Không ghi được vào", out)

    print()
    print("Kết luận:", "chạy đủ mọi công cụ." if ok_all else "vẫn dùng được, phần thiếu làm theo cách thay thế ở trên.")


if __name__ == "__main__":
    main()
