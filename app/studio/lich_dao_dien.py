#!/usr/bin/env python3
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
"""LỊCH TỰ ĐỘNG của Đạo diễn kênh (1.4.2 — anh: «ý tưởng video không có set lịch tự động và không chạy; để lịch mặc định và có nơi chỉnh»).

Mỗi hồ sơ một tệp <DATA>/dao-dien/lich-<hồ sơ>.json: {"lich": [mục], "khi_tat": bool}
  mục = {id, ten, tab, viec, truong: {...}, gio: "HH:MM", thu: [1..7] (1 = thứ 2 … 7 = chủ nhật), bat, lan_cuoi: "YYYY-MM-DD",
         ket_qua_cuoi, token_cuoi, mac_dinh?}
Hồ sơ mới có sẵn 2 mục MẶC ĐỊNH (đang bật, sửa / tắt / xoá được ở trang Lịch):
  · «Ý tưởng video mỗi sáng» 7:00 hằng ngày → thẻ «Kịch bản hôm nay» trong đoạn chat tab Lên ý tưởng (AI tự chọn ý theo Bộ não);
  · «Đọc số liệu kênh hằng tuần» thứ 2 8:00 → thẻ «Đọc số liệu tuần» trong tab Báo cáo kênh (cần link kênh — chưa có thì nhắc dán link).
Bộ hẹn giờ chạy trong máy chủ Studio (mỗi 60 s): mục đến giờ hôm nay mà chưa chạy → gửi đúng như khách bấm thẻ; Studio mở muộn (máy tắt lúc
đến giờ) → chạy BÙ một lần trong ngày đó. Đang có việc dựng chạy → hoãn tới lượt sau (không tranh máy). Lỗi → ghi ket_qua_cuoi, hôm sau thử lại.
«Chạy cả khi Studio tắt» (Windows): khách bấm → Task Scheduler mở Studio ngầm vào giờ sớm nhất mỗi ngày (mo.py --chi-bat); lịch chạy như trên.
"""
import json, os, re, subprocess, sys, threading, time, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import du_lieu as D  # noqa: E402

TEN_TAC_VU = "GENoS Studio - Lich Dao dien"
_KHOA = threading.Lock()
_SV = {"m": None}                       # mô-đun máy chủ (vong() gán) — bat_dau cần các cổng gửi của nó


def _p(hs):
    return os.path.join(D.DATA, "dao-dien", f"lich-{hs}.json")


def _mac_dinh():
    return [{"id": "y-tuong-sang", "ten": "Ý tưởng video mỗi sáng", "tab": "y_tuong", "viec": "kich_ban", "truong": {},
             "gio": "07:00", "thu": [1, 2, 3, 4, 5, 6, 7], "bat": True, "mac_dinh": True},
            {"id": "so-lieu-tuan", "ten": "Đọc số liệu kênh hằng tuần", "tab": "bao_cao", "viec": "so_lieu", "truong": {"link": ""},
             "gio": "08:00", "thu": [1], "bat": True, "mac_dinh": True}]


def doc(hs):
    try:
        with open(_p(hs), encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict) and isinstance(d.get("lich"), list):
            return d
    except (OSError, ValueError):
        pass
    return {"lich": _mac_dinh(), "khi_tat": False}


def _chuan(m):
    """kiểm khuôn một mục lịch người dùng gửi → mục sạch; sai → ValueError"""
    import dao_dien_kenh as K
    if not isinstance(m, dict):
        raise ValueError("mục lịch hỏng")
    viec = str(m.get("viec") or "")
    if viec not in K.VIEC:
        raise ValueError(f"việc «{viec}» không có trong Đạo diễn")
    gio = str(m.get("gio") or "")
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", gio):
        raise ValueError("giờ phải dạng HH:MM (vd 07:00)")
    thu = sorted({int(x) for x in (m.get("thu") or []) if str(x).isdigit() and 1 <= int(x) <= 7})
    if not thu:
        raise ValueError("chọn ít nhất một ngày trong tuần")
    tab = str(m.get("tab") or K.VIEC[viec].get("nhom") or "")
    if tab not in {t["ma"] for t in K.TAB}:
        tab = next((t["ma"] for t in K.TAB if viec in t["viec"]), "tro_ly")
    truong = {str(k): str(v)[:2000] for k, v in (m.get("truong") or {}).items() if isinstance(v, (str, int, float))}
    if truong.get("link") and not re.match(r"https?://\S+$", truong["link"].strip()):
        raise ValueError("link kênh phải bắt đầu bằng http:// hoặc https://")
    return {"id": str(m.get("id") or f"l{int(time.time() * 1000)}")[:40], "ten": str(m.get("ten") or K.VIEC[viec]["ten"])[:80],
            "tab": tab, "viec": viec, "truong": truong, "gio": gio, "thu": thu, "bat": bool(m.get("bat", True)),
            "lan_cuoi": m.get("lan_cuoi"), "ket_qua_cuoi": m.get("ket_qua_cuoi"), "token_cuoi": m.get("token_cuoi"), "mac_dinh": bool(m.get("mac_dinh"))}


def luu(hs, d):
    with _KHOA:
        os.makedirs(os.path.dirname(_p(hs)), exist_ok=True)
        D.ghi_json(_p(hs), d, giu_bak=False)
    return d


def cap_nhat(hs, b):
    """POST /api/ho-so/<hs>/dao-dien/lich — {lich: [...]} thay cả danh sách | {chay_ngay: id} | {khi_tat: bool}"""
    D.chi_tiet_ho_so(hs)
    d = doc(hs)
    if isinstance(b.get("lich"), list):
        cu = {m["id"]: m for m in d["lich"]}
        moi = []
        for m in b["lich"][:20]:
            x = _chuan(m)
            if x["id"] in cu:                                   # giữ dấu vết chạy của mục cũ
                for k in ("lan_cuoi", "ket_qua_cuoi", "token_cuoi"):
                    x[k] = cu[x["id"]].get(k) if x.get(k) is None else x[k]
            moi.append(x)
        d["lich"] = moi
    if "khi_tat" in b:
        d["khi_tat"] = bool(b["khi_tat"])
        d["khi_tat_loi"] = dang_ky_khi_tat(d) if os.name == "nt" else "chỉ có trên Windows — trên Mac giữ Studio mở để lịch chạy"
    luu(hs, d)
    if b.get("chay_ngay"):
        m = next((x for x in d["lich"] if x["id"] == b["chay_ngay"]), None)
        if not m:
            raise ValueError("không có mục lịch này")
        return dict(d, chay=_chay(hs, m, ep=True))
    return d


def _gio_som_nhat():
    ds = []
    for f in os.listdir(os.path.join(D.DATA, "dao-dien")) if os.path.isdir(os.path.join(D.DATA, "dao-dien")) else []:
        if f.startswith("lich-") and f.endswith(".json"):
            try:
                d = json.load(open(os.path.join(D.DATA, "dao-dien", f), encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if d.get("khi_tat"):
                ds += [m["gio"] for m in d.get("lich") or [] if m.get("bat")]
    return min(ds) if ds else None


def dang_ky_khi_tat(d):
    """Windows Task Scheduler: mở Studio ngầm (mo.py --chi-bat) vào giờ sớm nhất mỗi ngày → lịch chạy bù trong máy chủ. → lỗi | None"""
    gio = _gio_som_nhat()
    try:
        if not gio:
            subprocess.run(["schtasks", "/Delete", "/TN", TEN_TAC_VU, "/F"], capture_output=True, timeout=30, creationflags=0x08000000)
            return None
        py = D.py_skill().replace("python.exe", "pythonw.exe")
        py = py if os.path.isfile(py) else D.py_skill()
        lenh = f'"{py}" "{os.path.join(HERE, "mo.py")}" --chi-bat'
        r = subprocess.run(["schtasks", "/Create", "/F", "/SC", "DAILY", "/ST", gio, "/TN", TEN_TAC_VU, "/TR", lenh],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, creationflags=0x08000000)
        return None if r.returncode == 0 else ((r.stderr or r.stdout or "").strip()[:200] or f"schtasks mã {r.returncode}")
    except (OSError, subprocess.SubprocessError) as e:
        return f"{type(e).__name__}: {e}"


def _chay(hs, m, ep=False):
    """gửi một mục lịch như khách bấm thẻ → chuỗi kết quả (ghi vào mục)"""
    import dao_dien_kenh as K
    sv = _SV["m"] or sys.modules.get("__main__")
    if m["viec"] == "so_lieu" and not str(m["truong"].get("link") or "").strip():
        kq = "chưa có link kênh — vào Đạo diễn › Trợ lý › Lịch tự động, dán link kênh vào mục «Đọc số liệu kênh hằng tuần»"
        try:                                                     # nhắc ngay trong đoạn chat của tab
            v = K.viec_tab(hs, m["tab"])
            D.them_tin(v["id"], "he_thong", f"Lịch «{m['ten']}» đến giờ nhưng chưa chạy được: {kq}.")
        except Exception:
            pass
    else:
        try:
            r = K.bat_dau(sv, hs, {"tab": m["tab"], "viec": m["viec"], "truong": dict(m["truong"], **({"chu_de": ""} if m["viec"] == "kich_ban" else {})),
                                   "lich": m["id"]})
            kq = "đã gửi" + (f" (việc {r.get('id')})" if isinstance(r, dict) and r.get("id") else "")
        except Exception as e:
            kq = f"lỗi: {str(e)[:200]}"
    hom_nay = time.strftime("%Y-%m-%d")

    def f(d):
        for x in d["lich"]:
            if x["id"] == m["id"]:
                x["lan_cuoi"] = hom_nay if not ep or kq.startswith("đã") else x.get("lan_cuoi")
                x["ket_qua_cuoi"] = time.strftime("%H:%M %d/%m ") + kq
        return d
    luu(hs, f(doc(hs)))
    return kq


def _den_gio(m, bay):
    if not m.get("bat") or m.get("lan_cuoi") == time.strftime("%Y-%m-%d", time.localtime(bay)):
        return False
    lt = time.localtime(bay)
    if (lt.tm_wday + 1) not in m.get("thu", []):
        return False
    h, p = (int(x) for x in m["gio"].split(":"))
    return (lt.tm_hour, lt.tm_min) >= (h, p)


def vong(sv):
    """luồng nền của máy chủ: mỗi 60 s xét mọi hồ sơ (bản quyền + Claude sẵn sàng mới gửi; việc dựng đang chạy → hoãn)"""
    def chay():
        time.sleep(45)
        while True:
            try:
                bay = time.time()
                for h in D.ds_ho_so():
                    hs = h.get("ten") if isinstance(h, dict) else h
                    if not hs or not os.path.isfile(_p(hs)) and not _co_dao_dien(hs):
                        continue
                    d = doc(hs)
                    for m in d["lich"]:
                        if _den_gio(m, bay):
                            if getattr(sv, "DONG_CO", None) is not None and getattr(sv.DONG_CO, "chay", None):
                                if any(not str((D.doc_viec(v) or {}).get("loai") or "").startswith("dao_dien") for v in list(sv.DONG_CO.chay)):
                                    continue                    # đang dựng video → hoãn, lượt sau thử lại
                            if not os.path.isfile(_p(hs)):
                                luu(hs, d)
                            print(f"lịch Đạo diễn [{hs}] «{m['ten']}»: {_chay(hs, m)}", flush=True)
            except Exception:
                print("lịch Đạo diễn lỗi:\n" + traceback.format_exc()[-800:], flush=True)
            time.sleep(60)
    threading.Thread(target=chay, daemon=True, name="lich-dao-dien").start()


def _co_dao_dien(hs):
    """hồ sơ đã từng dùng Đạo diễn (có Bộ não Đạo diễn) → lịch mặc định có hiệu lực; hồ sơ học/thử chưa dùng thì không tự chạy"""
    try:
        import dao_dien_kenh as K
        return os.path.isfile(K.p_bo_nao(hs))
    except Exception:
        return False
