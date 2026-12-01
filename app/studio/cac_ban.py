#!/usr/bin/env python3
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""GenOS 1.3.x — GIỮ CÁC BẢN ĐÃ GIAO.

Trước đây giao lại (sửa video) ghi đè đúng tên tệp trong thư mục giao → bản trước mất, khách không so được, không quay lại được.
Nay: ngay trước khi tệp giao bị thay, bản đang nằm đó được giữ vào  <thư mục giao>/cac-ban/<tên>-<YYYYmmdd-HHMMSS>.mp4
(mốc giờ = giờ sửa của chính tệp đó). Cùng ổ thì dùng LIÊN KẾT CỨNG: không chép lại dữ liệu, chỉ tốn chỗ khi bản mới thật sự khác.

Chỉ dùng thư viện chuẩn — lõi v3 (cau_noi.py) nạp tệp này theo đường dẫn, bao.py / server.py import thẳng.

    giu(dst)                 → đường dẫn bản vừa giữ | None (không có gì để giữ / không giữ được — KHÔNG bao giờ chặn việc giao)
    tro_tin_cu(v, p)         → sửa tại chỗ các tin «video» cũ của việc v đang trỏ p sang bản đã giữ tương ứng; trả số tin đã đổi
                               (1.4.0: thẻ trỏ bản giữ đã bị dọn được đánh dấu `da_don`)
    la_ban_giu(p)            → p có phải tệp trong cac-ban/ không
"""
import os, re, shutil, time, unicodedata

THU_MUC = "cac-ban"            # không bắt đầu bằng dấu chấm: /media của Studio không phục vụ thư mục ẩn
GIU_TOI_DA = 6                 # số bản cũ giữ cho mỗi video (bản cũ nhất bị xoá khi vượt)
_MOC = re.compile(r"-(\d{8}-\d{6})$")


def _thu(dst):
    return os.path.join(os.path.dirname(os.path.abspath(dst)), THU_MUC)


def la_ban_giu(p):
    return os.path.basename(os.path.dirname(os.path.abspath(p))) == THU_MUC


def ds(dst):
    """các bản đã giữ của tệp giao dst → [(giờ sửa, đường dẫn)] cũ → mới"""
    thu = _thu(dst)
    nfc = lambda x: unicodedata.normalize("NFC", x)             # ổ HFS+ trả tên dạng NFD → so theo NFC
    goc, duoi = os.path.splitext(nfc(os.path.basename(dst)))
    ra = []
    try:
        ten_ds = os.listdir(thu)
    except OSError:
        return ra
    for ten in ten_ds:
        g, d = os.path.splitext(nfc(ten))
        if d.lower() != duoi.lower() or not g.startswith(goc + "-") or not _MOC.search(g) or g[:_MOC.search(g).start()] != goc:
            continue
        p = os.path.join(thu, ten)
        try:
            ra.append((os.stat(p).st_mtime, p))
        except OSError:
            pass
    return sorted(ra)


def giu(dst, nguon_moi=None):
    """giữ tệp đang nằm ở dst trước khi nó bị thay. nguon_moi = tệp sắp chép vào: giống hệt (cỡ + giờ) thì không giữ (lần chạy lại `giao`)."""
    try:
        st = os.stat(dst)
        if nguon_moi:
            sm = os.stat(nguon_moi)
            if sm.st_size == st.st_size and st.st_mtime >= sm.st_mtime - 1:
                return None
        thu = _thu(dst)
        os.makedirs(thu, exist_ok=True)
        goc, duoi = os.path.splitext(os.path.basename(dst))
        p = os.path.join(thu, f"{goc}-{time.strftime('%Y%m%d-%H%M%S', time.localtime(st.st_mtime))}{duoi}")
        if not os.path.exists(p):
            try:
                os.link(dst, p)                             # cùng ổ: 0 byte thêm; dst sắp bị os.replace nên dữ liệu cũ ở lại với p
            except OSError:
                tam = p + ".tam"
                try:
                    shutil.copyfile(dst, tam)
                    os.utime(tam, (st.st_atime, st.st_mtime))   # giữ giờ sửa gốc: tro_tin_cu dựa vào giờ này
                    os.replace(tam, p)
                finally:                                    # 1.4.0 (rà soát, nhỏ 1): chép lỗi (ổ đầy) không để lại .tam mồ côi trong cac-ban/
                    if os.path.exists(tam):
                        try:
                            os.remove(tam)
                        except OSError:
                            pass
        cu = ds(dst)
        for _, x in cu[:-GIU_TOI_DA]:                       # chỉ dọn bản do chính mô-đun này giữ, bản cũ nhất trước
            try:
                os.remove(x)
            except OSError:
                pass
        return p
    except OSError:
        return None


def tro_tin_cu(v, p):
    """v = dict việc (đang giữ khoá, sửa tại chỗ). Tin «video» cũ trỏ p (tệp giao sắp có bản mới) → trỏ sang bản đã giữ có giờ sửa
    gần nhất mà KHÔNG muộn hơn lúc tin đó được báo (bản được giao lúc ấy). Không tìm được bản giữ → để nguyên."""
    p = os.path.abspath(p)
    ban = ds(p)
    n = 0
    if not ban:
        return n
    try:
        m_nay = os.stat(p).st_mtime                         # giờ sửa của bản ĐANG là tệp giao
    except OSError:
        m_nay = float("inf")
    for t in v.get("tin") or []:
        if t.get("vai") != "video" or not t.get("tep") or os.path.abspath(t["tep"]) != p:
            continue
        if float(t.get("luc") or 0) >= m_nay - 2:           # tin báo SAU khi bản hiện tại ra đời = chính bản hiện tại (báo hai lần) → giữ nguyên
            continue
        ung = [x for m, x in ban if m <= float(t.get("luc") or 0) + 2]
        if ung:
            t["tep_goc"] = p
            t["tep"] = ung[-1]
            n += 1
    danh_dau_da_don(v, p)
    return n


def danh_dau_da_don(v, p):
    """1.4.0 (rà soát, nhỏ 2): thẻ video cũ trỏ tới bản giữ đã bị dọn (vượt GIU_TOI_DA) → `da_don = True` để giao diện ghi rõ
    «bản này đã bị dọn» thay vì để khung video hỏng. Trả số thẻ vừa đánh dấu."""
    p = os.path.abspath(p)
    n = 0
    for t in v.get("tin") or []:
        if (t.get("vai") == "video" and t.get("tep_goc") and os.path.abspath(t["tep_goc"]) == p and not t.get("da_don")
                and la_ban_giu(t.get("tep") or "") and not os.path.exists(t["tep"])):
            t["da_don"] = True
            n += 1
    return n
