# -*- coding: utf-8 -*-
"""1.2.22 — chỉ mục NGHE của kho: mọi tệp sfx/nhạc → vector CLAP (512) + 3 nhãn nghe được → <kho_chi_muc>/clap.npz + clap-nhan.json.
Chạy tăng dần (tệp đã nghe, cùng cỡ + giờ sửa, bỏ qua); 1.2.23 (K-02): ghi theo lô + nhường CPU khi Studio dựng. python v3/kho/clap_chi_muc.py [--gioi-han N]
    nap() → {"ids": [...], "vec": np.ndarray(N,512), "nhan": {id: [[nhãn, độ gần]…]}} | None
"""
import os, sys, json, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung
from kho import clap as C

LOAI = ("sfx", "nhac")
_NAP = {}


def _tep():
    d = chung.duong("kho_chi_muc")
    return os.path.join(d, "clap.npz"), os.path.join(d, "clap-nhan.json")


def nap():
    p, pn = _tep()
    if not os.path.isfile(p):
        return None
    mt = os.path.getmtime(p)
    if _NAP.get("mt") != mt:
        z = np.load(p, allow_pickle=False)
        _NAP.update({"mt": mt, "ids": [str(x) for x in z["ids"]], "vec": z["vec"], "khoa": [str(x) for x in z["khoa"]],
                     "nhan": chung.doc_json(pn, {}) or {}})
        _NAP["chi_so"] = {i: k for k, i in enumerate(_NAP["ids"])}
    return _NAP


def _khoa(p):
    try:
        st = os.stat(p); return f"{st.st_size}|{int(st.st_mtime)}"
    except OSError:
        return ""


LO_GHI_TEP = 200          # 1.2.23 (K-02): ghi chỉ mục sau mỗi 200 tệp mới …
LO_GHI_GIAY = 120.0       # … hoặc mỗi 2 phút — Studio tắt / cập nhật giết tiến trình giữa chừng thì lần sau làm TIẾP, không mất trắng
HOI_DUNG_GIAY = 30.0      # mỗi 30 s hỏi Studio có đang dựng không → đang dựng thì ghi tiến độ rồi nghỉ, nhường CPU
CHO_DUNG_TOI_DA = 2 * 3600.0   # nghỉ chờ việc dựng quá 2 giờ → ghi tiến độ, thoát (lần mở Studio sau làm tiếp) — không chờ vô hạn


def _ghi(ds, nhan):
    """ds: {id: (vec, khoá)} → clap.npz + clap-nhan.json, NGUYÊN TỬ (tệp tạm + os.replace): bị giết giữa chừng thì bản cũ còn nguyên"""
    p, pn = _tep()
    ids = list(ds)
    tmp = p + f".{os.getpid()}.tmp.npz"
    try:
        np.savez(tmp, ids=np.array(ids), vec=np.stack([ds[i][0] for i in ids]) if ids else np.zeros((0, 512), np.float32),
                 khoa=np.array([ds[i][1] for i in ids]))
        for lan in range(10):                         # Windows: tim/goi_video đang np.load tệp cũ → replace lỗi thoáng qua
            try:
                os.replace(tmp, p)
                break
            except PermissionError:
                if lan == 9:
                    raise
                time.sleep(0.1 * (lan + 1))
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
    chung.ghi_json(pn, {i: nhan[i] for i in ids if i in nhan})


def _studio_dang_dung():
    """(True|False|None, mô tả) — None = không hỏi được Studio (chạy tay) → không chặn"""
    try:
        from kho import gan_nghia as _GN
        return _GN.studio_dang_dung()
    except Exception as ex:
        return None, f"không hỏi được Studio ({type(ex).__name__})"


def lap(gioi_han=None, log=print, hoi_dung=None, ngu=time.sleep):
    """nghe các tệp sfx/nhạc chưa nghe (hoặc đã đổi). 1.2.23 (K-02): ghi theo lô (LO_GHI_TEP tệp / LO_GHI_GIAY giây), nhường CPU khi Studio
    đang dựng (hoi_dung() → (True|False|None, mô tả), mặc định hỏi Studio qua gan_nghia.studio_dang_dung). → (số tệp trong chỉ mục, số mới)"""
    from kho import tim as T
    hoi_dung = hoi_dung or _studio_dang_dung
    T._nap()
    muc = [m for m in T._bo["muc"] if m.get("loai") in LOAI and m.get("duong") and os.path.isfile(m["duong"])]
    cu = nap() or {}
    cs = cu.get("chi_so") or {}
    # mục đã nghe từ lần trước GIỮ NGUYÊN trong mọi lần ghi giữa chừng (chưa duyệt tới ≠ đã mất); cuối lượt mới bỏ tệp không còn trong kho
    ds = {i: (cu["vec"][k], cu["khoa"][k]) for i, k in cs.items()}
    nhan = dict(cu.get("nhan") or {})
    con = set()                                       # id đã duyệt lượt này và còn trong chỉ mục
    moi = moi_chua_ghi = 0
    t0 = t_ghi = t_hoi = time.time()
    for k, m in enumerate(muc):
        kh = _khoa(m["duong"])
        if m["id"] in ds and ds[m["id"]][1] == kh:
            con.add(m["id"]); continue
        if gioi_han and moi >= gioi_han:
            ds.pop(m["id"], None)                     # đổi mà chưa nghe lại → bỏ vector cũ (như 1.2.22)
            continue
        if time.time() - t_hoi >= HOI_DUNG_GIAY:
            t_hoi = time.time()
            dang, mo_ta = hoi_dung()
            if dang:
                _ghi(ds, nhan); moi_chua_ghi = 0; t_ghi = time.time()
                log(f"  Studio đang dựng ({mo_ta}) — đã lưu {moi} tệp mới, tạm nghỉ để nhường máy")
                t_cho = time.time()
                while dang:
                    if time.time() - t_cho >= CHO_DUNG_TOI_DA:
                        log(f"chỉ mục nghe: Studio dựng liên tục quá {CHO_DUNG_TOI_DA / 3600:.0f} giờ — dừng, đã lưu {len(ds)} tệp; "
                            "lần mở Studio sau làm tiếp phần còn lại")
                        return len(ds), moi
                    ngu(HOI_DUNG_GIAY)
                    dang, mo_ta = hoi_dung()
                log("  Studio rảnh — nghe tiếp")
                t_hoi = time.time()
        v = C.vec_tieng(m["duong"], 60.0 if m["loai"] == "nhac" else 20.0)
        if v is None:
            ds.pop(m["id"], None)
            continue
        ds[m["id"]] = (v, kh); nhan[m["id"]] = C.nhan(v, 3); con.add(m["id"]); moi += 1; moi_chua_ghi += 1
        if moi_chua_ghi >= LO_GHI_TEP or (moi_chua_ghi and time.time() - t_ghi >= LO_GHI_GIAY):
            _ghi(ds, nhan); moi_chua_ghi = 0; t_ghi = time.time()
            log(f"  nghe {moi} tệp mới · {k + 1}/{len(muc)} · {time.time() - t0:.0f}s (đã lưu)")
    ds = {i: v for i, v in ds.items() if i in con}
    _ghi(ds, nhan)
    log(f"chỉ mục nghe: {len(ds)} tệp ({moi} mới) · {time.time() - t0:.0f}s")
    return len(ds), moi


TEP_MO_HINH = ["config.json", "preprocessor_config.json", "tokenizer.json", "onnx/audio_model_quantized.onnx", "onnx/text_model_quantized.onnx"]
KHO_MO_HINH = "Xenova/clap-htsat-unfused"          # bản ONNX của laion/clap-htsat-unfused (Apache-2.0)


HF_GIAY_CHO = "30"        # T4-16: mỗi lần đọc mạng của huggingface_hub chờ tối đa 30 s (mạng treo → lỗi rõ, không treo)
LUI_DAU_GIAY = 1800.0     # K-03: tải lỗi → lần thử sau lùi dần 30 phút, 1 giờ, 2 giờ … trần 24 giờ (không thử lại mỗi lần mở Studio)
LUI_TRAN_GIAY = 24 * 3600.0
NHAT_KY_TOI_DA = 256 * 1024


def duong_trang_thai():
    return os.path.join(chung.duong("kho_chi_muc"), "clap-trang-thai.json")


def trang_thai():
    """K-03/T4-16: {"co_mo_hinh", "giai_doan", "lan_thu", "loi", "luc", "lan_sau", "nguon", "so_tep_da_nghe", "luc_nghe", "cau"} —
    tab Kho (server_thu /api/kho/nghe-trang-thai) và Bác sĩ đọc để báo người dùng; tệp hỏng → coi như chưa có (không ném)."""
    t = chung.doc_json(duong_trang_thai(), {}) or {}
    t = t if isinstance(t, dict) else {}
    t["co_mo_hinh"] = C.co_san()
    if t["co_mo_hinh"]:
        t["cau"] = (f"Đã có mô hình nghe; đã nghe {t.get('so_tep_da_nghe', 0)} tệp sfx/nhạc"
                    + (f" (lúc {t['luc_nghe']})" if t.get("luc_nghe") else "") + "."
                    + (f" Lần nghe gần nhất lỗi: {t['loi_nghe']}" if t.get("loi_nghe") else ""))
    elif t.get("loi"):
        sau = t.get("lan_sau")
        t["cau"] = (f"Chưa tải được mô hình nghe kho (~163 MB): {t['loi']}"
                    + (f" — tự thử lại sau {time.strftime('%H:%M %d/%m', time.localtime(sau))}" if sau else "")
                    + ". Không ảnh hưởng dựng video; chỉ thiếu điểm 'nghe thật' khi tra SFX/nhạc.")
    else:
        t["cau"] = "Chưa có mô hình nghe kho — Studio tự tải nền khi máy rảnh."
    return t


def _ghi_trang_thai(**k):
    try:
        t = chung.doc_json(duong_trang_thai(), {}) or {}
        t = t if isinstance(t, dict) else {}
        t.update(k)
        chung.ghi_json(duong_trang_thai(), t)
    except OSError as ex:                              # ổ đầy / không ghi được: vẫn in ra stderr để không im lặng
        sys.stderr.write(f"(không ghi được trạng thái nghe kho: {ex})\n")


def _log(s):
    """in + ghi <kho_chi_muc>/clap-nhat-ky.log (Studio chạy tiến trình này với stdout/stderr = DEVNULL — trước đây mọi lỗi mất hẳn)"""
    print(s, flush=True)
    try:
        p = os.path.join(chung.duong("kho_chi_muc"), "clap-nhat-ky.log")
        if os.path.isfile(p) and os.path.getsize(p) > NHAT_KY_TOI_DA:
            os.replace(p, p + ".1")
        with open(p, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + str(s) + "\n")
    except OSError:
        pass


def nguon_tai():
    """[endpoint]: HF_ENDPOINT (nếu người dùng/mạng đặt) hoặc huggingface.co, rồi các gương dự phòng do nhà sản xuất/quản trị đặt —
    biến môi trường STUDIO_CLAP_GUONG (phân tách bằng dấu phẩy) hoặc cau-hinh v3.kho.clap_guong (chuỗi hoặc danh sách). Không tự bịa gương."""
    ds = [os.environ.get("HF_ENDPOINT") or "https://huggingface.co"]
    g = os.environ.get("STUDIO_CLAP_GUONG") or ""
    try:
        from kho import lich_su
        cg = lich_su.cau_hinh_kho().get("clap_guong")
    except Exception:
        cg = None
    them = [x.strip() for x in g.split(",") if x.strip()] + ([cg] if isinstance(cg, str) else [x for x in (cg or []) if isinstance(x, str)])
    for x in them:
        x = x.strip().rstrip("/")
        if x.startswith(("https://", "http://")) and x not in ds:
            ds.append(x)
    return ds


def _tai_tu(endpoint, log):
    os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", HF_GIAY_CHO)     # đặt TRƯỚC khi nạp huggingface_hub (đọc lúc import)
    os.environ.setdefault("HF_HUB_ETAG_TIMEOUT", HF_GIAY_CHO)
    from huggingface_hub import hf_hub_download
    os.makedirs(C.thu_muc(), exist_ok=True)
    for f in TEP_MO_HINH:
        hf_hub_download(KHO_MO_HINH, f, local_dir=C.thu_muc(), endpoint=endpoint)
        log(f"  đã tải {f} ({endpoint})")


def _cau_loi(ex):
    """lỗi tải → câu tiếng Việt người dùng hiểu (kèm tên lỗi gốc)"""
    ten = type(ex).__name__
    s = str(ex)[:200]
    if isinstance(ex, ImportError):
        return f"thiếu thư viện huggingface_hub ({s}) — chạy Bác sĩ máy để cài lại thư viện"
    if isinstance(ex, OSError) and getattr(ex, "errno", None) == 28:
        return "ổ đĩa đầy — giải phóng ổ rồi Studio sẽ tự thử lại"
    if "429" in s:
        return "máy chủ mô hình báo quá tải (429)"
    if any(k in (ten + s).lower() for k in ("timeout", "timed out")):
        return f"mạng quá chậm / bị treo khi tải ({ten})"
    if any(k in (ten + s).lower() for k in ("connection", "resolve", "proxy", "ssl", "offline", "getaddrinfo")):
        return f"không kết nối được máy chủ mô hình — mạng chặn, proxy hoặc đang offline ({ten})"
    return f"{ten}: {s}"


def tai_mo_hinh(log=print, ep=False):
    """máy chưa có mô hình nghe → tải 5 tệp (~163 MB) về <mo-hinh>/clap. 1.2.23 (K-03, T4-16): thử từng nguồn (HF, gương cấu hình) với
    thời hạn đọc mạng; ghi clap-trang-thai.json (thành công/lỗi + lý do + lúc + lần thử); lỗi → lùi lần thử sau (30 phút → … → 24 giờ),
    chưa tới lượt thì không thử (ep=True: thử ngay). → True khi có mô hình; False khi chưa (lý do trong trang_thai())."""
    if C.co_san():
        _ghi_trang_thai(giai_doan="co_mo_hinh", loi=None, lan_sau=None)
        return True
    t = trang_thai()
    if not ep and t.get("lan_sau") and time.time() < float(t["lan_sau"]):
        log(f"chưa tới lượt thử tải mô hình nghe (lần trước lỗi: {t.get('loi')}) — thử lại sau "
            f"{time.strftime('%H:%M %d/%m', time.localtime(float(t['lan_sau'])))}")
        return False
    lan = int(t.get("lan_thu") or 0) + 1
    _ghi_trang_thai(giai_doan="dang_tai", lan_thu=lan, luc=time.strftime("%Y-%m-%d %H:%M:%S"))
    loi_ds = []
    for ep_ in nguon_tai():
        try:
            _tai_tu(ep_, log)
            if C.co_san():
                _ghi_trang_thai(giai_doan="co_mo_hinh", loi=None, lan_sau=None, lan_thu=0, nguon=ep_,
                                luc=time.strftime("%Y-%m-%d %H:%M:%S"))
                log(f"đã tải mô hình nghe từ {ep_}")
                return True
            loi_ds.append(f"{ep_}: tải xong nhưng thiếu tệp mô hình")
        except Exception as ex:
            loi_ds.append(f"{ep_}: {_cau_loi(ex)}")
            log(f"  tải mô hình nghe từ {ep_} lỗi: {type(ex).__name__}: {str(ex)[:300]}")
            if isinstance(ex, ImportError):
                break
    lui = min(LUI_TRAN_GIAY, LUI_DAU_GIAY * (2 ** (lan - 1)))
    cau = "; ".join(loi_ds)
    _ghi_trang_thai(giai_doan="loi_tai", loi=cau, lan_sau=time.time() + lui, luc=time.strftime("%Y-%m-%d %H:%M:%S"))
    log(f"không tải được mô hình nghe (lần {lan}): {cau} — thử lại sau {lui / 60:.0f} phút")
    return False


def chay(gioi_han=None, tai=False, log=None):
    """luồng Studio gọi (`--tai`): tải mô hình khi tới lượt → nghe kho; mọi kết quả/lỗi ghi trạng thái + nhật ký. → mã thoát"""
    log = log or _log
    if tai:
        try:
            tai_mo_hinh(log=log)
        except Exception as ex:                       # lỗi ngoài dự kiến của chính bước tải — vẫn ghi lại, không im lặng
            _ghi_trang_thai(giai_doan="loi_tai", loi=_cau_loi(ex), luc=time.strftime("%Y-%m-%d %H:%M:%S"),
                            lan_sau=time.time() + LUI_DAU_GIAY)
            log(f"không tải được mô hình nghe: {type(ex).__name__}: {ex}")
    if not C.co_san():
        log("chưa có mô hình nghe (CLAP): " + C.thu_muc() + " — " + trang_thai()["cau"])
        return 2
    try:
        tong, moi = lap(gioi_han, log=log)
        _ghi_trang_thai(so_tep_da_nghe=tong, luc_nghe=time.strftime("%Y-%m-%d %H:%M:%S"), loi_nghe=None)
        return 0
    except Exception as ex:
        _ghi_trang_thai(loi_nghe=f"{type(ex).__name__}: {str(ex)[:200]}", luc_nghe=time.strftime("%Y-%m-%d %H:%M:%S"))
        log(f"nghe kho lỗi: {type(ex).__name__}: {ex} — phần đã nghe được giữ, lần sau làm tiếp")
        return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    gh = int(sys.argv[sys.argv.index("--gioi-han") + 1]) if "--gioi-han" in sys.argv else None
    sys.exit(chay(gh, tai="--tai" in sys.argv))
