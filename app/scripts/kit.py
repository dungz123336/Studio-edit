#!/usr/bin/env python3
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""Tra đường dẫn tài nguyên trong kho. Kho ở đâu do cau-hinh.json quyết định,
biến môi trường VIDEOKIT ghi đè được."""
import os, functools
import nen_tang as NT
import config

SUB = ["", "fonts", "fonts/tinh", "sfx", "music", "grids", "overlays", "luts",
       "characters", "titles", "cards", "nguon", "presets"]


KEM_THEO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "tai-nguyen")      # kho tài nguyên giải nén kèm gói (khác `kho/` = tài liệu công cụ)


def kho():
    """Thứ tự tìm: biến môi trường VIDEOKIT → cau-hinh.json → kho đi kèm trong gói.

    Bản bán kèm kho giải nén ra `<skill>/tai-nguyen`. Nếu đường dẫn trong cấu hình chưa có
    mà kho đi kèm thì có, dùng luôn kho đi kèm — người mua chạy được ngay, không
    phải sửa gì.
    """
    mt = os.environ.get("VIDEOKIT")
    if mt:
        return os.path.expanduser(mt)
    d = os.path.expanduser(config.lay("kho", "duong_dan",
                                      mac_dinh=NT.kho_mac_dinh()))
    if not os.path.isdir(d) and os.path.isdir(KEM_THEO):
        return KEM_THEO
    return d


def bo_mua():
    """Thư mục bộ tài nguyên mua thêm (cau-hinh.json → kho.bo_mua, biến môi trường BO_MUA ghi đè).
    Trả về chuỗi rỗng nếu người dùng không có bộ này — nơi gọi phải tự lùi về kho chính."""
    d = os.path.expanduser(os.environ.get("BO_MUA") or config.lay("kho", "bo_mua", mac_dinh="") or "")
    return d if d and os.path.isdir(d) else ""


# ───────── bộ tài nguyên quà tặng (~10 GB, tải từ Drive của người bán) — nhận theo thư mục con, không theo tên
BO_QUA = ("1.Kho nhạc và SFX", "1-1. SFX Trending Chọn Lọc", "2. Back Ground - Icon Trending",
          "3. 405 FONT Việt Hóa Edit Không Khó", "4. Lut màu", "5. Background động + Hiệu ứng chói lòa")


# 1.4.2: khách TỰ tải kho từ Google Drive của người bán (không tải từ hosting). Người bán dán link vào đây (hoặc cau-hinh.json
# "kho": {"link_bo_qua": "https://drive.google.com/..."}). Trống = app hiện «Link đang chờ người bán cập nhật».
LINK_BO_QUA = ""
CHO_LINK = "Link đang chờ người bán cập nhật"


def link_bo_qua():
    """→ link Drive của bộ quà tặng ('' nếu chưa có). Chỉ nhận https:// (không mở file:/javascript:)."""
    l = LINK_BO_QUA
    try:
        import json
        p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cau-hinh.json")
        c = json.load(open(p, encoding="utf-8")) if os.path.isfile(p) else {}
        k = c.get("kho") if isinstance(c, dict) else None
        if isinstance(k, dict) and isinstance(k.get("link_bo_qua"), str) and k["link_bo_qua"].strip():
            l = k["link_bo_qua"].strip()
    except Exception:
        pass
    return l if isinstance(l, str) and l.startswith("https://") and len(l) < 600 else ""


def _nfc(s):
    import unicodedata
    return unicodedata.normalize("NFC", s)


def tim_bo_mua(goc=None, sau=3):
    """Tìm bộ quà tặng đã tải về. Drive chia 10 GB thành nhiều zip → giải nén ra nhiều thư mục, mỗi thư mục chứa
    một phần → gộp lại bằng liên kết (không chép thêm dung lượng). Trả về đường dẫn dùng được, '' nếu chưa có."""
    ky = {_nfc(x) for x in BO_QUA}
    goc = goc or [os.path.expanduser(x) for x in ("~/Downloads", "~/Desktop", "~/Documents", "~/Movies", "~/Videos", "~")]
    phan, da = [], set()

    def quet(d, muc):
        if muc > sau or d in da:
            return
        da.add(d)
        try:
            con = [x for x in os.listdir(d) if not x.startswith(".")]
        except OSError:
            return
        if any(_nfc(x) in ky for x in con):
            phan.append(d); return
        for x in con:
            p = os.path.join(d, x)
            if os.path.isdir(p) and not os.path.islink(p) and x not in ("Library", "node_modules", ".Trash", "AppData"):
                quet(p, muc + 1)
    for g in goc:
        if os.path.isdir(g):
            quet(g, 0 if g != os.path.expanduser("~") else 2)
    if not phan:
        return ""
    du = [p for p in phan if ky <= {_nfc(x) for x in os.listdir(p)}]
    if len(phan) == 1 or (du and len(phan) == len(du)):
        return (du or phan)[0]
    return gop_bo_mua(phan)


def gop_bo_mua(phan, dich=None):
    """gộp nhiều phần giải nén thành 1 cây thư mục: thư mục thật, tệp là liên kết (Windows: liên kết cứng)"""
    import shutil
    dich = dich or os.path.join(os.path.dirname(kho()), "BoQuaTang-gop")
    hong = []
    for p in phan:
        for r, ds, fs in os.walk(p):
            rel = os.path.relpath(r, p)
            os.makedirs(os.path.join(dich, rel), exist_ok=True)
            for f in fs:
                d, s = os.path.join(dich, rel, f), os.path.join(r, f)
                if os.path.lexists(d):
                    if os.path.islink(d) and not os.path.exists(d):      # 1.2.21: liên kết hỏng (ổ/thư mục nguồn đã dời) → làm lại
                        try:
                            os.remove(d)
                        except OSError:
                            continue
                    else:
                        continue
                try:
                    os.symlink(s, d)
                except OSError:
                    try:
                        os.link(s, d)
                    except OSError:
                        try:
                            shutil.copy2(s, d)                          # 1.2.21: không liên kết được (khác ổ, không quyền) → chép thật
                        except OSError as e:
                            hong.append(f"{s}: {e}")
    if hong:
        print(f"  ! {len(hong)} tệp không gộp được vào {dich} (ví dụ: {hong[0][:120]})")
    return dich


@functools.lru_cache(maxsize=None)
def find(ten):
    """Tìm theo tên file. Không thấy thì báo rõ đã tìm ở đâu."""
    k = kho()
    for s in SUB:
        p = os.path.join(k, s, ten)
        if os.path.exists(p):
            return p
    if not os.path.isdir(k):
        raise FileNotFoundError(
            f"Chưa có kho tài nguyên ở {k}.\n"
            f"Dựng kho: python3 scripts/dung_kho.py {NT.kho_mac_dinh()}\n"
            f"Hoặc sửa 'kho.duong_dan' trong cau-hinh.json cho trỏ đúng chỗ.")
    raise FileNotFoundError(f"Không thấy '{ten}' trong {k} (đã tìm: {', '.join(s or '.' for s in SUB[1:])})")


def font(vai_tro):
    """font('phu_de') -> đường dẫn font phụ đề trong cau-hinh.json"""
    ten = config.lay("chu", vai_tro)
    if not ten:
        raise KeyError(f"cau-hinh.json chưa khai font cho vai trò '{vai_tro}'")
    return find(ten)


def preset(loai):
    """preset('kieu-chu') -> danh sách mẫu trong presets/kieu-chu.json (THƯ VIỆN THAM KHẢO của bộ CapCut, không phải mặc định)"""
    import json
    with open(find(f"{loai}.json"), encoding="utf-8") as f:
        return json.load(f)


SO_FONT_TOI_THIEU = 1          # kho dùng được khi có ít nhất 1 font đọc được + đủ dấu tiếng Việt (số đo vật lý, không phải gu)


def _font_viet(thu_muc, can=SO_FONT_TOI_THIEU):
    """→ (số font đủ dấu tiếng Việt đếm được (dừng ở `can`), tổng số tệp font). Kiểm bằng cmap (dung_kho.kiem_dau); không nạp được
    bộ kiểm → coi mọi tệp .ttf/.otf là font (không chặn oan)."""
    try:
        tep = sorted(f for f in os.listdir(thu_muc) if f.lower().endswith((".ttf", ".otf")) and not f.startswith("."))
    except OSError:
        return 0, 0
    try:
        from dung_kho import kiem_dau
    except Exception:
        return min(len(tep), can), len(tep)
    du = 0
    for f in tep:
        try:
            ok, _ = kiem_dau(os.path.join(thu_muc, f))
        except Exception:
            ok = False
        if ok:
            du += 1
            if du >= can:
                break
    return du, len(tep)


def kiem_tra():
    """Soát kho trước khi dựng. Trả về danh sách thiếu.
    1.2.23 (C-25): không kiểm TÊN font của người bán (phu_de/title_to/bia trong cấu hình) — chỉ kiểm có thư mục fonts/ và có ≥ 1
    font đọc được, đủ dấu tiếng Việt. (D-03): presets/ chỉ bắt buộc do-am-luong.json (số đo vật lý); kieu-chu / chuyen-canh /
    canh-tram là thư viện tham khảo của bộ CapCut — có thì dùng, thiếu không phải lỗi kho."""
    thieu = []
    k = kho()
    if not os.path.isdir(k):
        return [f"không có thư mục kho: {k}"]
    for s in ("fonts", "sfx", "music", "grids", "overlays", "presets"):
        d = os.path.join(k, s)
        try:
            rong = not os.path.isdir(d) or not os.listdir(d)
        except OSError:
            rong = True
        if rong:
            thieu.append(f"thư mục rỗng hoặc thiếu: {s}/")
    if os.path.isdir(os.path.join(k, "fonts")):
        du, tong = _font_viet(os.path.join(k, "fonts"))
        if du < SO_FONT_TOI_THIEU:
            thieu.append(f"fonts/ không có font nào đủ dấu tiếng Việt ({tong} tệp font)")
    if not os.path.exists(os.path.join(k, "presets", "do-am-luong.json")):
        thieu.append("thiếu presets/do-am-luong.json")
    return thieu


def _ghi_json_nguyen_tu(p, d):
    """ghi tệp tạm cạnh đích + fsync rồi os.replace (Windows đang giữ đích → thử lại ~4 s). Lỗi → OSError, tệp cũ nguyên vẹn."""
    import json, time
    tam = f"{p}.{os.getpid()}.tam"
    try:
        with open(tam, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        for i in range(5):
            try:
                os.replace(tam, p)
                break
            except PermissionError:
                if i == 4:
                    raise
                time.sleep(0.25 * 2 ** i)
    finally:
        if os.path.exists(tam):
            try:
                os.remove(tam)
            except OSError:
                pass


def _ghi_bo_mua(duong):
    """ghi kho.bo_mua vào cau-hinh.json của máy. 1.2.23 (C-17): đọc có bắt lỗi — tệp hỏng/không phải object thì báo và KHÔNG ghi
    đè (cai_dat / «Tự sửa tất cả» dựng lại cấu hình, cất bản hỏng); ghi nguyên tử. → True nếu đã ghi."""
    import json
    if not duong or not os.path.isdir(duong) or not any(os.scandir(duong)):        # 1.2.21: không ghi bo_mua rỗng/không tồn tại
        print(f"  ! không ghi kho.bo_mua: thư mục rỗng hoặc không tồn tại ({duong!r})")
        return False
    p = config.MAY
    d = {}
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8-sig") as f:
                d = json.load(f)
            if not isinstance(d, dict):
                raise ValueError(f"nội dung là {type(d).__name__}, không phải object")
            if not isinstance(d.get("kho"), dict):
                d["kho"] = {}
        except (OSError, ValueError) as e:
            print(f"  ! cau-hinh.json đang hỏng hoặc không đọc được ({type(e).__name__}: {e}) — KHÔNG ghi đè. "
                  "Mở Studio bấm «Tự sửa tất cả» (hoặc chạy scripts/cai_dat.py) để dựng lại cấu hình, rồi thử lại.")
            return False
    d.setdefault("kho", {})["bo_mua"] = duong
    try:
        _ghi_json_nguyen_tu(p, d)
    except OSError as e:
        print(f"  ! không ghi được cau-hinh.json ({type(e).__name__}: {e}) — ổ đầy hoặc tệp đang bị giữ; cấu hình cũ giữ nguyên.")
        return False
    return True


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "tim-bo-mua":
        b = tim_bo_mua()
        if b:
            print(f"Đã thấy bộ tài nguyên quà tặng: {b}")
            if "--ghi" in sys.argv:
                if not _ghi_bo_mua(b):
                    sys.exit(1)
                print("Đã ghi vào cau-hinh.json (kho.bo_mua). Chạy: ban_do_kho.py lap để cập nhật bản đồ kho.")
        else:
            print("Chưa thấy bộ quà tặng. Tải từ " + (link_bo_qua() or "link Google Drive (" + CHO_LINK + ")")
                  + ", giải nén vào thư mục Tải xuống (Downloads) rồi chạy lại.")
        sys.exit(0)
    print("Kho:", kho())
    t = kiem_tra()
    if t:
        print("\nTHIẾU:")
        for x in t:
            print("  -", x)
    else:
        print("kho đủ dùng")
        for s in SUB[1:]:
            d = os.path.join(kho(), s)
            if os.path.isdir(d):
                print(f"  {s:12} {len(os.listdir(d)):4} file")
