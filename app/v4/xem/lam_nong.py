# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.3.0 — CHUẨN BỊ SẴN xem trước cho trình chỉnh sửa (chạy nền, ưu tiên thấp) ngay sau khi giao video:
proxy nền + proxy bản đã dựng + ảnh lớp phủ cả video (bộ đệm trên đĩa) → người dùng bấm «Trình chỉnh sửa» là phát mượt ngay.
Chạy: python lam_nong.py <thư mục dự án>"""
import os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def chay(d):
    import api, khung as K
    t0 = time.time()
    try:
        api._dam_bao(d)                       # dự án 1.2.x chưa có du-an.json → di trú trước
        api._nen_xem(d)
    except Exception as e:
        print("nen_xem:", e)
    try:
        api._ban_xem(d)
    except Exception as e:
        print("ban_xem:", e)
    for ten in ("_dai_anh", "_song_am"):          # dải ảnh + sóng âm cho dòng thời gian
        try:
            getattr(api, ten)(d)
        except Exception as e:
            print(ten, e)
    try:
        dur = K._nap(d)["dur"]
        tu = 0.0
        while tu < dur:
            K.lop_phu_khoang(d, tu, tu + 5 - 1 / 12, fps=12, rong=540)
            tu += 5
    except Exception as e:
        print("lop_phu:", e)
    print(f"đã chuẩn bị xem trước {d} trong {time.time() - t0:.0f} s")


def bat_nen(d, py=None):
    """gọi từ máy chủ công cụ / API: chạy tiến trình nền ưu tiên thấp, không chờ"""
    import subprocess
    co = 0
    if os.name == "nt":
        co = 0x08000000 | 0x00004000          # CREATE_NO_WINDOW | BELOW_NORMAL_PRIORITY_CLASS
    try:
        subprocess.Popen([py or sys.executable, "-X", "utf8", os.path.abspath(__file__), d], cwd=os.path.dirname(os.path.dirname(HERE)),
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=co,
                         **({} if os.name == "nt" else {"start_new_session": True}))
        return True
    except OSError:
        return False


if __name__ == "__main__":
    if os.name != "nt":
        try:
            os.nice(10)
        except OSError:
            pass
    chay(os.path.abspath(sys.argv[1]))
