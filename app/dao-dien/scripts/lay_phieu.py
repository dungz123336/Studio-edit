#!/usr/bin/env python3
"""Chép file đi kèm skill ra thư mục đầu ra để gửi người dùng.

Cách dùng:
    python3 lay_phieu.py                    # phiếu Word nạp Bộ não
    python3 lay_phieu.py --file dien-thoai  # bản điện thoại cho Kiến thức dự án
    python3 lay_phieu.py --file ca-hai      # cả hai
    (thêm --out <thư mục> nếu muốn chọn chỗ lưu)

In ra đường dẫn từng file. Sau đó hiển thị file cho người dùng tải.
"""
import argparse
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.normpath(os.path.join(HERE, "..", "assets"))
FILES = {
    "phieu": "Phieu-nap-bo-nao-Agent-Dao-Dien-GenOS.docx",
    "dien-thoai": "Agent-Dao-Dien-Ban-Dien-Thoai.md",
}


def output_dir():
    env = os.environ.get("AGENT_DAO_DIEN_OUT")
    if env:
        try:
            os.makedirs(env, exist_ok=True)
        except OSError:
            pass
    for p in (env, "/mnt/user-data/outputs"):
        if p and os.path.isdir(p) and os.access(p, os.W_OK):
            return p
    p = os.path.join(os.getcwd(), "outputs")
    try:
        os.makedirs(p, exist_ok=True)
        if os.access(p, os.W_OK):
            return p
    except OSError:
        pass
    p = os.path.join(tempfile.gettempdir(), "agent_dao_dien")
    os.makedirs(p, exist_ok=True)
    return p


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Chép phiếu Word hoặc bản điện thoại ra thư mục đầu ra")
    ap.add_argument("--file", default="phieu", choices=["phieu", "dien-thoai", "ca-hai"])
    ap.add_argument("--out", help="thư mục đích (bỏ trống thì tự chọn)")
    a = ap.parse_args()
    keys = ["phieu", "dien-thoai"] if a.file == "ca-hai" else [a.file]
    dest_dir = a.out or output_dir()
    os.makedirs(dest_dir, exist_ok=True)
    for k in keys:
        src = os.path.join(ASSETS, FILES[k])
        if not os.path.exists(src):
            print(f"Không thấy {FILES[k]} trong skill." + (" Chuyển sang nạp nhanh qua chat." if k == "phieu" else ""))
            continue
        dest = os.path.join(dest_dir, FILES[k])
        shutil.copyfile(src, dest)
        print("Đã chép:", os.path.abspath(dest))


if __name__ == "__main__":
    main()
