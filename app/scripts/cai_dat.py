#!/usr/bin/env python3
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""Bộ cài 1 lệnh — Mac và Windows. Chạy bằng python bất kỳ (≥ 3.9) trên máy:

    Mac:      python3 ~/.claude/skills/tro-ly-edit-video/scripts/cai_dat.py
    Windows:  py %USERPROFILE%\\.claude\\skills\\tro-ly-edit-video\\scripts\\cai_dat.py

Làm: kiểm ffmpeg → tạo .venv Python 3.12 (qua uv) → cài gói đúng hệ điều hành → tải trước model nhận giọng →
ghi đường dẫn kho vào cau-hinh.json nếu chưa có → in báo cáo `nen_tang.py`. Chạy lại nhiều lần cũng an toàn.
"""
import json, os, platform, shutil, subprocess, sys

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(SKILL, "studio"))
from moi_truong import python_da_chon
WIN = platform.system() == "Windows"
MAC_ARM = platform.system() == "Darwin" and platform.machine() == "arm64"
SELECTED_PYTHON = python_da_chon()
VENV = os.path.dirname(os.path.dirname(SELECTED_PYTHON)) if SELECTED_PYTHON else os.path.join(SKILL, ".venv")
PY = SELECTED_PYTHON or (os.path.join(VENV, "Scripts", "python.exe") if WIN else os.path.join(VENV, "bin", "python"))


def buoc(t):
    print(f"\n▶ {t}")


def chay(c, **kw):
    print("  $ " + " ".join(c))
    return subprocess.run(c, **kw)


def ghi_json_nguyen_tu(p, d):
    """1.2.23 (C-17): ghi tệp tạm cạnh đích + fsync rồi os.replace — mất điện / ổ đầy giữa chừng không để lại cau-hinh.json cụt.
    Lỗi ghi → OSError (nơi gọi báo người dùng), tệp tạm được dọn."""
    tam = f"{p}.{os.getpid()}.tam"
    try:
        with open(tam, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tam, p)
    finally:
        if os.path.exists(tam):
            try:
                os.remove(tam)
            except OSError:
                pass


def co_font(kho):
    """1.2.23 (D-01): kho có ít nhất một tệp font (.ttf/.otf) trong <kho>/fonts — không chỉ có thư mục. Khách tự làm rỗng fonts/
    (hoặc lần dựng kho cũ mất mạng để lại fonts/ rỗng) thì bước dựng kho chạy lại."""
    d = os.path.join(os.path.expanduser(kho), "fonts")
    try:
        return any(f.lower().endswith((".ttf", ".otf")) and not f.startswith(".") for f in os.listdir(d))
    except OSError:
        return False


def _doc_dict(p):
    """→ dict trong tệp JSON p. Thiếu tệp → FileNotFoundError; rỗng / cụt / không phải object → ValueError."""
    with open(p, encoding="utf-8-sig") as f:
        d = json.load(f)
    if not isinstance(d, dict):
        raise ValueError(f"nội dung là {type(d).__name__}, không phải object")
    return d


def _vot_duong(tho, khoa):
    """vớt `"<khoa>": "<đường>"` từ tệp cấu hình hỏng (giữ đường kho / bộ quà khách đã có) — chỉ nhận khi thư mục còn tồn tại"""
    import re
    m = re.search(r'"' + khoa + r'"\s*:\s*"((?:[^"\\]|\\.)*)"', tho)
    if not m:
        return ""
    try:
        d = json.loads('"' + m.group(1) + '"')
    except ValueError:
        return ""
    return d if d and os.path.isdir(os.path.expanduser(d)) else ""


def doc_cau_hinh(p, mau):
    """1.2.23 (C-17): đọc cau-hinh.json mà không bao giờ làm bộ cài chết.
    - chưa có → dựng từ cau-hinh.mau.json (ghi nguyên tử);
    - hỏng (rỗng, cụt vì mất điện / ổ đầy, sai dạng) → đổi tên thành cau-hinh.json.hong-<ngày-giờ> (giữ để đối chiếu), dựng lại từ mẫu,
      vớt lại kho.duong_dan / kho.bo_mua nếu đọc được và thư mục còn, in rõ cho người dùng.
    → dict cấu hình (đã ghi xuống đĩa nếu phải dựng lại)."""
    try:
        return _doc_dict(p)
    except FileNotFoundError:
        hong, tho = None, ""
    except (OSError, ValueError) as e:                          # JSONDecodeError là ValueError
        hong = e
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                tho = f.read()
        except OSError:
            tho = ""
    try:
        cfg = _doc_dict(mau)
    except (OSError, ValueError) as e:
        print(f"  ! không đọc được cau-hinh.mau.json ({type(e).__name__}) — dựng cấu hình trống")
        cfg = {}
    if hong is not None:
        import time
        luu = f"{p}.hong-{time.strftime('%Y%m%d-%H%M%S')}"
        try:
            os.replace(p, luu)
            print(f"  ! cau-hinh.json hỏng ({type(hong).__name__}: {str(hong)[:120]}) — đã cất bản hỏng thành {os.path.basename(luu)},"
                  " dựng lại từ mẫu.")
        except OSError as e:
            print(f"  ! cau-hinh.json hỏng ({type(hong).__name__}) và không cất được bản hỏng ({e}) — ghi đè bằng bản dựng lại từ mẫu.")
        if not isinstance(cfg.get("kho"), dict):
            cfg["kho"] = {}
        kho = cfg["kho"]
        for k in ("duong_dan", "bo_mua"):
            v = _vot_duong(tho, k)
            if v:
                kho[k] = v
                print(f"  giữ lại kho.{k} từ bản hỏng: {v}")
    ghi_json_nguyen_tu(p, cfg)
    return cfg


def main():
    sys.stdout.reconfigure(line_buffering=True)   # in xen kẽ đúng thứ tự với lệnh con
    if platform.system() not in ("Windows", "Darwin"):   # 1.2.23 (C-07, quyết định anh 14/11): Linux CHƯA hỗ trợ — báo rõ, không chặn
        print("! Linux chưa được hỗ trợ chính thức — Studio chỉ hỗ trợ Windows và macOS. Vẫn thử cài theo yeu-cau-linux.txt, "
              "nhưng không bảo đảm chạy được (chưa có bộ cài, chưa hỗ trợ CapCut).")
    buoc("Kiểm ffmpeg")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        print("  THIẾU ffmpeg. Cài rồi chạy lại:")
        print("    Windows: winget install Gyan.FFmpeg   (mở lại cửa sổ dòng lệnh sau khi cài)" if WIN
              else "    Mac:     brew install ffmpeg")
        return 1
    print("  có")

    buoc("Kiểm uv (trình cài Python)")
    uv = shutil.which("uv")
    if not uv:
        print("  THIẾU uv. Cài rồi chạy lại:")
        print("    Windows: winget install astral-sh.uv" if WIN else "    Mac:     brew install uv")
        return 1
    print("  có")

    buoc("Tạo môi trường Python 3.12 riêng cho skill")
    if not os.path.exists(PY):
        if SELECTED_PYTHON:
            print("  Môi trường đã chọn bị thiếu; mở lại start.bat để kiểm tra. Không tự tạo môi trường khác.")
            return 1
        if chay([uv, "venv", "--python", "3.12", VENV]).returncode:
            return 1
    else:
        print("  đã có")
    try:                                    # 1.2.12: chốt gốc .venv sang thư mục 3.12 cố định của uv (không gãy khi uv nâng bản vá)
        sys.path.insert(0, os.path.join(SKILL, "studio"))
        import sua_venv
        print("  " + sua_venv.chua()[1])
    except Exception as e:
        print("  (chưa chốt được gốc Python:", e, ")")

    buoc("Cài gói Python cho " + ("Mac Apple Silicon" if MAC_ARM else "Windows" if WIN else platform.system()))
    yc = os.path.join(SKILL, "yeu-cau-mac.txt" if MAC_ARM else "yeu-cau-win.txt" if WIN else "yeu-cau-linux.txt")   # 1.2.19 (E4)
    if not os.path.isfile(yc):
        yc = os.path.join(SKILL, "yeu-cau-win.txt")
    if chay([uv, "pip", "install", "--python", PY, "-r", yc]).returncode:
        return 1
    if WIN:                                   # 1.2.22: rapidocr kéo onnxruntime (CPU) đè DirectML → cài lại DirectML, tách người chạy trên card
        chay([uv, "pip", "install", "--python", PY, "--reinstall", "--no-deps", "onnxruntime-directml"])

    buoc("Tải trước model nhận giọng (~1,5 GB, một lần)")
    tai = "from faster_whisper import WhisperModel; WhisperModel('mobiuslabsgmbh/faster-whisper-large-v3-turbo', device='cpu', compute_type='int8')"
    # 1.2.19 (E1): faster-whisper trên MỌI hệ. 1.2.23 (C-10): bỏ bước tải thêm model mlx ~1,6 GB cho Mac Apple Silicon (không ai dùng).
    if chay([PY, "-c", tai]).returncode:
        print("  ! Chưa tải được model nhận giọng (thường do mạng chập chờn / proxy chặn huggingface.co). Không sao — lần dựng đầu sẽ tự"
              " tải lại; hoặc chạy lại cai_dat.py khi mạng ổn.")

    buoc("Cấu hình máy (cau-hinh.json)")
    p = os.path.join(SKILL, "cau-hinh.json")
    mau = os.path.join(SKILL, "cau-hinh.mau.json")
    # lần cài đầu: tạo từ mẫu; cập nhật về sau không đụng file này. 1.2.23 (C-17): tệp hỏng không làm chết bộ cài / "Tự sửa tất cả"
    try:
        cfg = doc_cau_hinh(p, mau)
    except OSError as e:
        print(f"  ✗ Không ghi được cau-hinh.json ({type(e).__name__}: {e}) — ổ đầy hoặc thư mục skill bị khoá. Giải phóng ổ rồi chạy lại.")
        return 1
    if not isinstance(cfg.get("kho"), dict):
        cfg["kho"] = {}
    kho = cfg["kho"]
    if not isinstance(kho.get("duong_dan"), str):
        kho["duong_dan"] = ""
    mac_dinh = os.path.expanduser("~/Videos/VideoKit-Free" if WIN else "~/Movies/VideoKit-Free")
    kem = os.path.join(SKILL, "tai-nguyen")
    if not kho.get("duong_dan") or not os.path.isdir(os.path.expanduser(kho["duong_dan"])):
        # 1.2.14: cấu hình ĐÃ ghi đường kho (chưa tạo) → tạo ĐÚNG chỗ đó; không lặng lẽ đổi sang thư mục mặc định
        # (bản 1.2.13 chuyển tài nguyên vào ~/Videos/VideoKit-Free của bản cài khác trên cùng máy và XOÁ kho đi kèm).
        dich = os.path.expanduser(kho["duong_dan"]) if kho.get("duong_dan") else mac_dinh
        if os.path.isdir(kem) and not os.path.isdir(os.path.join(dich, "fonts")):
            if os.path.isdir(dich) and os.listdir(dich):
                print(f"  ! {dich} đã có dữ liệu khác — không ghi vào; dùng kho đi kèm gói tại chỗ")
                dich = kem
            else:
                os.makedirs(os.path.dirname(dich), exist_ok=True)
                shutil.copytree(kem, dich, dirs_exist_ok=True)   # CHÉP (không chuyển, không xoá kho đi kèm)
                print(f"  đã chép kho tài nguyên đi kèm ra {dich}")
        kho["duong_dan"] = dich
        try:
            ghi_json_nguyen_tu(p, cfg)
        except OSError as e:
            print(f"  ✗ Không ghi được cau-hinh.json ({type(e).__name__}: {e}) — ổ đầy? Giải phóng ổ rồi chạy lại.")
            return 1
    print(f"  kho: {kho['duong_dan']}")
    if not co_font(kho["duong_dan"]):
        buoc("Dựng kho tài nguyên sạch bản quyền (~8 phút, ~240 MB, chỉ làm 1 lần)")
        print("  Font miễn phí OFL tải từ Google Fonts; tiếng động, nhạc, nền lưới, LUT tự tổng hợp — không lấy của ai.")
        if chay([PY, os.path.join(SKILL, "scripts", "dung_kho.py"), os.path.expanduser(kho["duong_dan"])]).returncode:
            print("  Dựng kho lỗi (thường do mất mạng khi tải font) — chạy lại cai_dat.py là được.")
            return 1

    buoc("Tìm bộ tài nguyên quà tặng ~10 GB (nhạc, SFX, 405 font Việt hoá, LUT, nền động)")
    r = subprocess.run([PY, os.path.join(SKILL, "scripts", "kit.py"), "tim-bo-mua", "--ghi"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("  " + (r.stdout.strip().splitlines() or ["(không có kết quả)"])[0])
    if "Chưa thấy" in r.stdout:
        print("  → Không bắt buộc. Tải về sau rồi nói với Claude: \"tìm bộ tài nguyên quà tặng\".")

    buoc("Font tĩnh cho phụ đề và bộ phong cách")
    if chay([PY, os.path.join(SKILL, "scripts", "tao_font_tinh.py")]).returncode:
        print("  ! Tạo font tĩnh chưa xong (lỗi in ngay trên) — không chặn cài; chạy lại cai_dat.py để thử lại.")
    buoc("Bản đồ kho (để tra nhạc/tiếng động theo mood)")
    if chay([PY, os.path.join(SKILL, "scripts", "ban_do_kho.py"), "lap"], stdout=subprocess.DEVNULL).returncode:
        print("  ! Lập bản đồ kho chưa xong (lỗi in ngay trên) — trình duyệt Kho trong Studio có thể thiếu mục; chạy lại cai_dat.py.")

    buoc("Báo cáo máy")
    chay([PY, os.path.join(SKILL, "scripts", "nen_tang.py")])
    buoc("Bản quyền")
    r = subprocess.run([PY, os.path.join(SKILL, "scripts", "ban_quyen.py"), "kiem"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("  " + r.stdout.strip())
    if "CHƯA" in r.stdout:
        print("  → Kích hoạt bằng mã nhận khi mua:  <python của skill> scripts/ban_quyen.py kich-hoat <MÃ>")
    print("\nXong. Mở Claude Code, kéo file quay vào và gõ: \"dựng video này\".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
