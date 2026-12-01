# -*- coding: utf-8 -*-
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""Bộ não — kiểm bài học, quản lý hồ sơ cá nhân.

    python3 nao.py ho-so               # hồ sơ đang dùng + danh sách hồ sơ
    python3 nao.py ho-so tao <ten>     # tạo hồ sơ mới TRỐNG (từ khuôn _mau) — gu học từ video / kênh của chính người dùng
    python3 nao.py ho-so dung <ten>    # chuyển hồ sơ
    python3 nao.py noi-hoc             # thư mục ghi bài học mới (người dùng: cua-toi · người bán: nguoi-ban)
    python3 nao.py kiem <file.md>      # kiểm bài học mới: đủ mục, có phần chống sao chép, không đè cái cũ

1.2.23 (C-24): GỠ `nap` / `tim` / `chi-muc` / `quy-trinh` của bộ công cụ 1.x — đọc nao/goc/ + nao/QUY-TRINH-CHUAN.md (không có trong
gói → nổ), in bản kê kho của ban_ke_kho.py (đã xoá) và đánh dấu phiếu 12 bước (đã thôi dùng). Lõi v3 nạp hồ sơ qua `v2/st.py`.
"""
import os, re, shutil, sys, unicodedata

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAO = os.path.join(SKILL, "nao")
KT, CN = (os.path.join(NAO, x) for x in ("kien-thuc", "ca-nhan"))
# 1.2.23 (C-27, quyết định anh 14/11 — Studio trắng): GỠ ba "bộ phong cách mẫu" của người bán (nao/phong-cach-mau: soi-dong ·
# bien-tap · neon — font, màu, nhịp, mức nhạc, hiệu ứng hợp/cấm của người bán trộn thẳng vào hồ sơ khách). Hồ sơ mới luôn TRỐNG.
# `--tu <bộ>` của bản cũ bị BỎ QUA có báo (không lỗi) — bên gọi cũ vẫn tạo được hồ sơ trống.
TEN_HO_SO = re.compile(r"^(?!_)[\w.-]{1,64}$")         # một cấp thư mục, không dấu phân cách / "..", không bắt đầu "_" (khuôn _mau)


def bo_phong_cach():
    """C-27: không còn bộ phong cách mẫu — giữ hàm (trả rỗng) cho bên gọi cũ"""
    return []


def ho_so():
    if os.environ.get("HO_SO", "").strip():       # Studio ghim hồ sơ theo việc
        return os.environ["HO_SO"].strip()
    try:
        return open(os.path.join(CN, "HIEN-TAI"), encoding="utf-8").read().strip()
    except OSError:
        return ""


def dau(p):
    """đọc front matter --- ... --- thành dict"""
    s = open(p, encoding="utf-8").read()
    m = re.match(r"---\n(.*?)\n---\n", s, re.S)
    d = {}
    if m:
        for ln in m.group(1).splitlines():
            if ":" in ln:
                k, v = ln.split(":", 1)
                d[k.strip()] = v.strip()
    return d, s


LOP_KT = ("nguoi-ban", "cua-toi")      # bài người bán (theo bản cập nhật) · bài người dùng tự học (không bao giờ bị đè)


def bai_hoc():
    """→ danh sách đường dẫn tương đối 'nguoi-ban/2026-…md', 'cua-toi/…md'"""
    ds = []
    for lop in LOP_KT:
        d = os.path.join(KT, lop)
        if os.path.isdir(d):
            ds += [f"{lop}/{f}" for f in sorted(os.listdir(d)) if f.endswith(".md") and f[0].isdigit()]
    return ds


def la_may_nguoi_ban():
    """1.2.23 (B-20): máy người bán = có THẺ NGƯỜI BÁN ký số gắn mã máy (ban_quyen.nguoi_ban) — không còn tin tệp NGUOI-BAN
    (tệp rỗng ai cũng tạo được). Không kiểm được (thiếu thư viện…) → coi là máy người dùng (ghi vào cua-toi, không bao giờ mất bài)."""
    try:
        sys.path.insert(0, os.path.join(SKILL, "scripts"))
        import ban_quyen
        return bool(ban_quyen.nguoi_ban())
    except Exception:
        return False


def noi_hoc():
    """thư mục ghi bài học mới: máy người bán (thẻ người bán ký số) → nguoi-ban, còn lại → cua-toi"""
    lop = "nguoi-ban" if la_may_nguoi_ban() else "cua-toi"
    d = os.path.join(KT, lop); os.makedirs(d, exist_ok=True)
    return d


def kiem(p):
    loi = []
    d, s = dau(p)
    for k in ("nguon", "ngay", "the", "do_tin_cay"):
        if not d.get(k) or d[k].startswith("<"):
            loi.append(f"thiếu/chưa điền `{k}` ở phần đầu")
    for muc in ("## Nguyên tắc rút ra", "## Đối chiếu với não cũ", "## Dấu ấn riêng của nguồn"):
        if muc not in s:
            loi.append(f"thiếu mục «{muc}»")
    if re.search(r"#[0-9A-Fa-f]{6}", s.split("## Dấu ấn riêng")[0]):   # kể cả khi bài thiếu hẳn mục Dấu ấn
        loi.append("có mã màu cụ thể trong phần nguyên tắc — màu của nguồn là dấu ấn, chuyển xuống mục «Dấu ấn riêng»")
    if os.path.dirname(os.path.abspath(p)) not in [os.path.join(KT, l) for l in LOP_KT]:
        loi.append("bài học phải nằm trong nao/kien-thuc/cua-toi/ (hoặc nguoi-ban/ trên máy người bán) — xem `nao.py noi-hoc`")
    ten = os.path.basename(p)
    cung_ten = [b for b in bai_hoc() if os.path.basename(b) == ten and os.path.join(KT, b) != os.path.abspath(p)]
    if cung_ten:
        loi.append(f"trùng tên bài cũ {cung_ten[0]} — đặt tên mới, không ghi đè")
    print("ĐẠT — bài học hợp lệ" if not loi else "CHƯA ĐẠT:\n  - " + "\n  - ".join(loi))
    return not loi


def tao_ho_so(ten):
    """tạo hồ sơ TRỐNG nao/ca-nhan/<ten> từ khuôn _mau. 1.2.23 (C-26): làm ở thư mục tạm cạnh đích rồi đổi tên một lần — hỏng giữa
    chừng (ổ đầy, khuôn thiếu, bị khoá) thì dọn sạch thư mục tạm, KHÔNG để lại hồ sơ dở (trước: thư mục dở nằm lại → tạo lại báo
    "đã có hồ sơ"). Khuôn thiếu cau-hinh.json (gói cũ bỏ tệp này) → tạo cau-hinh.json rỗng {} (Studio điền tên kênh/màu khách chọn).
    → đường dẫn hồ sơ. Lỗi → RuntimeError câu tiếng Việt."""
    ten = unicodedata.normalize("NFC", str(ten or "").strip())
    if not TEN_HO_SO.match(ten) or ten in (".", ".."):
        raise RuntimeError(f"tên hồ sơ «{ten}» không hợp lệ — chỉ dùng chữ, số, '-', '_', '.' (tối đa 64 ký tự, không bắt đầu bằng '_')")
    dich = os.path.join(CN, ten)
    if os.path.exists(dich):
        raise RuntimeError(f"Hồ sơ {ten} đã có — không ghi đè.")
    mau = os.path.join(CN, "_mau")
    if not os.path.isdir(mau):
        raise RuntimeError(f"thiếu khuôn hồ sơ {mau} — cài lại Studio (Tự sửa tất cả)")
    tam = os.path.join(CN, f".tao-{ten}-{os.getpid()}")
    try:
        if os.path.exists(tam):
            shutil.rmtree(tam)
        shutil.copytree(mau, tam)
        ch = os.path.join(tam, "cau-hinh.json")
        if not os.path.isfile(ch):
            with open(ch, "w", encoding="utf-8") as f:
                f.write("{}\n")
        os.rename(tam, dich)                                  # một bước: hoặc có hồ sơ đủ, hoặc không có gì
    except FileExistsError:
        shutil.rmtree(tam, ignore_errors=True)
        raise RuntimeError(f"Hồ sơ {ten} vừa được tạo ở lượt khác — không ghi đè.")
    except OSError as e:
        shutil.rmtree(tam, ignore_errors=True)                # chỉ dọn phần của lượt này — không đụng `dich` (có thể của lượt khác)
        raise RuntimeError(f"không tạo được hồ sơ {ten} ({type(e).__name__}: {e}) — ổ đầy hoặc thiếu quyền ghi; chưa để lại gì, thử lại")
    return dich


def lenh_ho_so(args):
    if not args:
        hs = ho_so()
        print(f"Hồ sơ đang dùng: {hs or '(chưa có)'}")
        print("Có:", ", ".join(x for x in sorted(os.listdir(CN)) if os.path.isdir(os.path.join(CN, x)) and not x.startswith((".", "_"))))
        return
    if args[0] == "tao" and len(args) > 1:
        if "--tu" in args:   # C-27: bộ phong cách mẫu đã gỡ — bỏ qua, vẫn tạo hồ sơ trống
            print("Lưu ý: không còn bộ phong cách mẫu (--tu bị bỏ qua) — tạo hồ sơ TRỐNG; gu học từ video / kênh của chính người dùng.")
        try:
            dich = tao_ho_so(args[1])
        except RuntimeError as e:
            sys.exit(str(e))
        print(f"Đã tạo {dich}. Hỏi người dùng theo HOI.md (hoặc học từ video / kênh của họ) rồi chỉnh cau-hinh.json + phong-cach.md.")
    elif args[0] == "dung" and len(args) > 1:
        if not os.path.isdir(os.path.join(CN, args[1])):
            sys.exit(f"Không có hồ sơ {args[1]}.")
        open(os.path.join(CN, "HIEN-TAI"), "w", encoding="utf-8").write(args[1] + "\n")
        print(f"Đang dùng hồ sơ: {args[1]}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        lenh_ho_so([])
    elif a[0] == "kiem" and len(a) > 1:
        sys.exit(0 if kiem(a[1]) else 1)
    elif a[0] == "noi-hoc":
        print(noi_hoc())
    elif a[0] == "ho-so":
        lenh_ho_so(a[1:])
    elif a[0] in ("nap", "tim", "chi-muc", "quy-trinh"):
        sys.exit(f"`nao.py {a[0]}` thuộc bộ công cụ 1.x đã gỡ (1.2.23). Dựng video: `v2/st.py bat-dau …` rồi `v2/st.py nhanh doc` "
                 "(máy tự nạp hồ sơ kênh) — xem SKILL.md.")
    else:
        print(__doc__)
        sys.exit(2)
