# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.3.0 — KỸ THUẬT VIÊN AI chạy ngầm cho máy yếu / máy lỗi (anh chốt 25/11, câu 8).

Khi máy khách yếu (hạng C/D, không có card cho AI, mã hoá phần mềm) hoặc LỖI MÁY lặp lại (ffmpeg treo, hết RAM, card lỗi, nghe chữ hỏng),
một lượt AI ngữ cảnh sạch đọc thông số máy + bảng hạng máy + nhật ký lỗi gần đây rồi chọn cấu hình chạy được.

KHÔNG sửa mã: gói phát hành có chữ ký (sửa một dòng là gói hỏng). AI chỉ được đổi CẤU HÌNH trong danh sách trắng dưới đây — hạng máy, chỉ dùng
CPU, mô hình nghe chữ, từng tham số công suất của bảng hạng máy, ngưỡng treo ffmpeg. Máy kiểm từng giá trị; mỗi lần đổi lưu lịch sử để hoàn tác
(«Đo lại» ở bảng Máy vẫn xoá trạng thái lỗi phần cứng như cũ).
"""
import glob, json, os, re, sys, threading, time, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
for _p in (HERE, os.path.join(APP, "v3")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import du_lieu as D  # noqa: E402

P_TT = os.path.join(D.DATA, "ky-thuat-vien.json")
P_LS = os.path.join(D.DATA, "ky-thuat-vien.jsonl")
LOI_MAY = re.compile(r"out of memory|MemoryError|CUDA|cublas|cudnn|887A|DXGI|device (hung|removed)|nvenc|hwaccel|ffmpeg.{0,40}(treo|lỗi|error|timeout)|"
                     r"TIMEOUT|Killed|onnxruntime|DmlExecutionProvider|không đủ (RAM|bộ nhớ)|faster.whisper|ctranslate2|Illegal instruction", re.I)
WHISPER = ("tiny", "base", "small", "medium", "large-v3", "large-v3-turbo", "turbo")
COMPUTE = ("int8", "int8_float16", "int8_float32", "float16", "float32")

LOI = """Bạn là KỸ THUẬT VIÊN của phần mềm dựng video chạy trên máy khách. Máy này yếu hoặc vừa gặp lỗi máy. Chọn CẤU HÌNH để phần mềm chạy
ỔN ĐỊNH trên đúng máy này (ổn định trước, nhanh sau). Bạn KHÔNG sửa mã — chỉ đổi các khoá cấu hình dưới đây, và chỉ khi có lý do từ số đo / lỗi.

KHOÁ ĐƯỢC ĐỔI (bỏ qua khoá không cần đổi). KHÔNG có khoá ép hạng: hạng máy luôn là kết quả đo; bạn chỉ hạ TẠM từng tham số vì lỗi thật
(máy tự nâng lại khi hết hạn mà không còn lỗi). Lỗi chỉ của AI trên card (onnxruntime / DmlExecutionProvider / CUDA của tách người)
thì máy đã tự chuyển AI sang CPU — KHÔNG được tắt card mã hoá/giải mã vì lỗi đó.
- "tang_toc": "auto"|"cpu" — "cpu" = không dùng card cho giải mã / mã hoá / AI. CHỈ khi chính bộ mã hoá/giải mã phần cứng (nvenc, qsv, amf,
  hwaccel, cuvid, d3d11va) lỗi lặp lại hoặc driver hỏng.
- "whisper_model": {whisper} · "whisper_compute": {compute} — mô hình nghe chữ (nhỏ hơn = nhẹ RAM, nhanh hơn, kém chính xác hơn).
- "tham_so": {{tên tham số của bảng hạng máy: số}} — đè từng tham số (vd khuc_song_song 1 khi hết RAM; proxy_cao 540).
- "ffmpeg_im_toi_da_giay": số 120–3600 — ffmpeg không tiến bao lâu thì coi là treo (máy chậm cần lâu hơn).

THÔNG SỐ MÁY: {may}
HẠNG MÁY HIỆN TẠI + LÝ DO: {hang}
BẢNG THAM SỐ THEO HẠNG: {bang}
CẤU HÌNH ĐANG ĐÈ: {dang_de}
LỖI MÁY GẦN ĐÂY (mới nhất cuối):
{loi}

CHỈ trả JSON: {{"doi": {{…chỉ các khoá cần đổi…}}, "ly_do": "2–3 câu, nói theo số đo / lỗi cụ thể", "bao_khach": "1 câu cho khách (không thuật ngữ)"}}
"""


def _doc(p, m=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return m


def _ghi(p, o):
    D.ghi_json(p, o)


def loi_gan_day(gio=72, toi_da=40, tu=0.0):
    """dòng lỗi máy trong các việc + nhật ký dự án gần đây (mới nhất cuối). 1.4.2: `tu` = chỉ lỗi sau mốc này (lỗi mới)"""
    han = max(time.time() - gio * 3600, float(tu or 0))
    ra = []
    try:
        for f in glob.glob(os.path.join(D.VIEC, "*.json")):
            if os.path.getmtime(f) < han:
                continue
            v = _doc(f, {}) or {}
            for t in v.get("tin") or []:
                if isinstance(t, dict) and t.get("vai") in ("loi", "he_thong") and float(t.get("luc") or 0) >= han and LOI_MAY.search(str(t.get("noi_dung"))):
                    ra.append((float(t["luc"]), "việc: " + str(t["noi_dung"])[:300]))
    except OSError:
        pass
    try:
        import don_rac
        goc = don_rac.thu_muc_du_an()
        for d in sorted(glob.glob(os.path.join(goc, "*")), key=lambda p: -os.path.getmtime(p))[:12]:
            nk = os.path.join(d, "nhat-ky.txt")
            if os.path.isfile(nk) and os.path.getmtime(nk) >= han:
                with open(nk, encoding="utf-8", errors="replace") as fh:
                    for dong in fh.readlines()[-400:]:
                        if LOI_MAY.search(dong):
                            ra.append((os.path.getmtime(nk), f"dự án {os.path.basename(d)}: {dong.strip()[:300]}"))
    except Exception:
        pass
    ra.sort()
    return [x[1] for x in ra][-toi_da:]


def _gia_tri_hop_le(doi):
    """kiểm từng khoá theo danh sách trắng → (dict hợp lệ, [lý do bỏ])"""
    import chung
    ok, bo = {}, []
    for k, v in (doi or {}).items():
        if k == "hang_may":
            bo.append("không còn ép hạng máy (1.4.2) — hạng là kết quả đo")
        elif k == "tang_toc" and v in ("auto", "cpu"):
            ok[k] = v
        elif k == "whisper_model" and v in WHISPER:
            ok[k] = v
        elif k == "whisper_compute" and v in COMPUTE:
            ok[k] = v
        elif k == "ffmpeg_im_toi_da_giay" and isinstance(v, (int, float)) and 120 <= v <= 3600:
            ok[k] = int(v)
        elif k == "tham_so" and isinstance(v, dict):
            ts = {}
            for k2, v2 in v.items():
                mau = chung.BANG_HANG["A"].get(k2)
                if mau is None:
                    bo.append(f"tham số lạ {k2}")
                elif isinstance(mau, str) and isinstance(v2, str) and re.fullmatch(r"[\w.-]{1,30}", v2):
                    ts[k2] = v2
                elif isinstance(mau, (int, float)) and isinstance(v2, (int, float)) and 0 <= v2 <= 4096:
                    ts[k2] = int(v2) if isinstance(mau, int) else float(v2)
                else:
                    bo.append(f"giá trị sai cho {k2}: {v2}")
            if ts:
                ok[k] = ts
        else:
            bo.append(f"khoá không được phép / giá trị sai: {k}={v}")
    return ok, bo


P_DE = os.path.join(D.DATA, "ky-thuat-vien-de.json")
HAN_DE_GIAY = 72 * 3600          # 1.4.2: tham số hạ tạm sống 72 giờ; còn lỗi máy thì lần chạy sau gia hạn, hết lỗi thì tự về số đo


def _ap(ok):
    """ghi cấu hình. 1.4.2: tham số hạ tạm → <DATA>/ky-thuat-vien-de.json (khoá phần cứng + hạn), KHÔNG còn ghi ép vào cau-hinh.json;
    whisper vào cau-hinh.json v3.whisper; tang_toc + ngưỡng treo vào cài đặt Studio. → bản trước (để hoàn tác)"""
    import chung
    p = os.path.join(APP, "cau-hinh.json")
    g = _doc(p, {}) or {}
    v3 = g.setdefault("v3", {}) if isinstance(g.get("v3"), dict) or "v3" not in g else {}
    truoc = {"v3": json.loads(json.dumps(v3)), "cai_dat": {k: D.cai_dat().get(k) for k in ("tang_toc", "ffmpeg_im_toi_da_giay")},
             "de": _doc(P_DE, None)}
    if "whisper_model" in ok:
        v3.setdefault("whisper", {})["model"] = ok["whisper_model"]
    if "whisper_compute" in ok:
        v3.setdefault("whisper", {})["compute"] = ok["whisper_compute"]
    if any(k in ok for k in ("whisper_model", "whisper_compute")):
        g["v3"] = v3
        D.ghi_json(p, g)
    if "tham_so" in ok:
        cu = _doc(P_DE, {}) or {}
        ts = dict(cu.get("tham_so") or {}) if cu.get("khoa") == chung.khoa_chuan() else {}
        ts.update(ok["tham_so"])
        _ghi(P_DE, {"tham_so": ts, "khoa": chung.khoa_chuan(), "luc": time.time(), "het_han": time.time() + HAN_DE_GIAY})
    cd = {k: ok[k] for k in ("tang_toc", "ffmpeg_im_toi_da_giay") if k in ok}
    if cd:
        moi = D.cai_dat()
        moi.update(cd)
        D.luu_cai_dat(moi)
    return truoc


def hoan_tac():
    """trả cấu hình về trước lần đổi gần nhất của kỹ thuật viên"""
    tt = _doc(P_TT, {}) or {}
    truoc = tt.get("truoc")
    if not truoc:
        return False
    p = os.path.join(APP, "cau-hinh.json")
    g = _doc(p, {}) or {}
    g["v3"] = truoc.get("v3") or {}
    D.ghi_json(p, g)
    if truoc.get("de"):
        _ghi(P_DE, truoc["de"])
    else:
        try:
            os.remove(P_DE)
        except OSError:
            pass
    moi = D.cai_dat()
    moi.update({k: v for k, v in (truoc.get("cai_dat") or {}).items() if v is not None})
    D.luu_cai_dat(moi)
    tt["truoc"] = None
    tt["hoan_tac_luc"] = time.time()
    _ghi(P_TT, tt)
    return True


def chay(ly_do_goi="", ep=False):
    """một lượt kỹ thuật viên. → {"ok", "doi", "ly_do", "bao_khach"} | {"ok": False, "loi"}"""
    import chung
    import luot_phu
    pc = chung.phan_cung()
    hm = chung.hang_may(pc)
    loi = loi_gan_day()
    may = {k: pc.get(k) for k in ("he", "luong", "ram_gb", "gpu", "vram_gb", "ort", "hwaccel", "encoder", "hwaccel_loi", "encoder_loi", "ort_loi")}
    try:
        import shutil
        may["o_trong_gb"] = round(shutil.disk_usage(chung.duong("du_an")).free / 2**30, 1)
    except Exception:
        pass
    g = _doc(os.path.join(APP, "cau-hinh.json"), {}) or {}
    dang_de = {"v3": g.get("v3") or {}, "tang_toc": D.cai_dat().get("tang_toc"), "ffmpeg_im_toi_da_giay": D.cai_dat().get("ffmpeg_im_toi_da_giay")}
    cd = D.cai_dat()
    mdl = cd.get("model_phu") if cd.get("model_phu") not in (None, "", "giong_chinh") else cd.get("model")
    loi_ = LOI.format(whisper=" | ".join(WHISPER), compute=" | ".join(COMPUTE), may=json.dumps(may, ensure_ascii=False),
                      hang=json.dumps({k: hm.get(k) for k in ("hang", "ly_do", "mo_ta_may") if k in hm}, ensure_ascii=False, default=str)[:3000],
                      bang=json.dumps(chung.BANG_HANG, ensure_ascii=False), dang_de=json.dumps(dang_de, ensure_ascii=False),
                      loi="\n".join(loi) or "(không có lỗi máy gần đây — máy yếu theo thông số)")
    o, r = luot_phu.goi_json(loi_, kiem=lambda o: None if isinstance(o, dict) and isinstance(o.get("doi"), dict) else "cần {doi: {...}, ly_do}",
                             nhan="ky_thuat_vien", model=mdl)
    tt = _doc(P_TT, {}) or {}
    tt.update(luc=time.time(), khoa=chung.khoa_chuan(), goi_vi=ly_do_goi, so_loi=len(loi))
    if o is None:
        tt["loi"] = r.get("loai_loi") or r.get("loi")
        _ghi(P_TT, tt)
        return {"ok": False, "loi": tt["loi"]}
    ok, bo = _gia_tri_hop_le(o.get("doi"))
    if ok.get("tang_toc") == "cpu" and loi and all(_chi_loi_ai(x) for x in loi):
        ok.pop("tang_toc")                                  # 1.4.2: lỗi CHỈ của AI trên card (DML/ORT) → máy đã tự cho AI chạy CPU,
        bo.append("không tắt card mã hoá vì lỗi chỉ của AI trên card")   # không tắt NVENC (đo 26/11: dựng chậm ~3 lần vì tắt nhầm)
    truoc = _ap(ok) if ok else None
    if ok:
        tt["truoc"] = truoc
    tt.update(doi=ok, bo=bo, ly_do=str(o.get("ly_do") or "")[:800], bao_khach=str(o.get("bao_khach") or "")[:300], loi=None)
    _ghi(P_TT, tt)
    try:
        with open(P_LS, "a", encoding="utf-8") as f:
            f.write(json.dumps({"luc": time.time(), "goi_vi": ly_do_goi, "doi": ok, "bo": bo, "truoc": truoc, "ly_do": tt["ly_do"]}, ensure_ascii=False) + "\n")
    except OSError:
        pass
    try:                                                    # đổi hạng / tham số → lõi đọc lại cấu hình ở tiến trình sau
        chung._CFG = None
    except Exception:
        pass
    return {"ok": True, "doi": ok, "bo": bo, "ly_do": tt["ly_do"], "bao_khach": tt["bao_khach"]}


_AI_TREN_CARD = re.compile(r"onnxruntime|DmlExecutionProvider|CUDAExecutionProvider|887A|DXGI|device (hung|removed)", re.I)
_MA_HOA_CARD = re.compile(r"nvenc|qsv|amf|hwaccel|cuvid|d3d11va|videotoolbox", re.I)


def _chi_loi_ai(dong):
    """dòng lỗi CHỈ là AI trên card (tách người / dò mặt chạy ONNX) — không dính bộ mã hoá / giải mã phần cứng"""
    return bool(_AI_TREN_CARD.search(dong)) and not _MA_HOA_CARD.search(dong)


def can_chay():
    """→ lý do cần chạy (chuỗi) hoặc "".
    1.4.2: CHỈ khi có ≥ 2 lỗi máy MỚI (sau lần chạy trước) trong 24 giờ. Không còn chạy vì «máy yếu» (hạng là kết quả đo, không cần
    AI hạ trước) và không chạy lại khi số lỗi GIẢM vì lỗi cũ trôi ra ngoài 24 giờ (L07-9)."""
    tt = _doc(P_TT, {}) or {}
    if time.time() - float(tt.get("luc") or 0) < 2 * 3600:
        return ""
    moi = loi_gan_day(gio=24, tu=float(tt.get("luc") or 0))
    if len(moi) >= 2:
        return f"{len(moi)} lỗi máy mới trong 24 giờ"
    return ""


def don_ep_cu():
    """1.4.2 (chạy một lần lúc Studio bật, mọi máy): bản ≤ 1.4.1 để kỹ thuật viên ÉP hạng vào cau-hinh.json (v3.hang_may +
    v3.hang_may_tham_so — vd máy anh 26/11: hạng C, 1 khúc song song) và tắt card mã hoá (tang_toc=cpu) vì lỗi CHỈ của AI trên card.
    Bỏ các ép đó để máy chạy theo số đo thật; ghi lại vào nhật ký kỹ thuật viên. → danh sách việc đã làm."""
    lam = []
    p = os.path.join(APP, "cau-hinh.json")
    g = _doc(p, None)
    if isinstance(g, dict) and isinstance(g.get("v3"), dict) and any(k in g["v3"] for k in ("hang_may", "hang_may_tham_so")):
        cu = {k: g["v3"].pop(k) for k in ("hang_may", "hang_may_tham_so") if k in g["v3"]}
        try:
            D.ghi_json(p, g)
            lam.append(f"bỏ ép hạng cũ trong cau-hinh.json: {json.dumps(cu, ensure_ascii=False)}")
        except OSError as e:
            lam.append(f"chưa bỏ được ép hạng cũ ({type(e).__name__}: {e})")
    ls = []
    try:
        with open(P_LS, encoding="utf-8") as f:
            ls = [json.loads(x) for x in f if x.strip()]
    except (OSError, ValueError):
        pass
    ktv_dat_cpu = any((x.get("doi") or {}).get("tang_toc") == "cpu" for x in ls)
    if ktv_dat_cpu and D.cai_dat().get("tang_toc") == "cpu" and not D.cai_dat().get("tang_toc_khach"):
        moi = D.cai_dat()
        moi["tang_toc"] = "auto"
        D.luu_cai_dat(moi)
        lam.append("trả tăng tốc phần cứng về tự động (kỹ thuật viên cũ đã tắt card mã hoá vì lỗi của AI trên card)")
    if lam:
        try:
            with open(P_LS, "a", encoding="utf-8") as f:
                f.write(json.dumps({"luc": time.time(), "goi_vi": "nâng cấp 1.4.2", "doi": {}, "bo": [], "don_ep_cu": lam}, ensure_ascii=False) + "\n")
        except OSError:
            pass
        print("kỹ thuật viên 1.4.2: " + " · ".join(lam), flush=True)
    return lam


def nen():
    """luồng nền: 90 s sau khi bật, rồi mỗi 30 phút — cần thì gọi kỹ thuật viên (bản quyền hợp lệ + có Claude Code)"""
    def vong():
        time.sleep(90)
        while True:
            try:
                ly = can_chay()
                if ly and D.cai_dat().get("ky_thuat_vien", True):
                    import nao_noi
                    if nao_noi._duoc_goi_ai():
                        kq = chay(ly)
                        tt = _doc(P_TT, {}) or {}
                        tt["so_loi_luc_chay"] = len(loi_gan_day(gio=24))
                        _ghi(P_TT, tt)
                        print(f"kỹ thuật viên AI ({ly}): {json.dumps(kq, ensure_ascii=False)[:400]}", flush=True)
            except Exception:
                print("kỹ thuật viên AI lỗi:\n" + traceback.format_exc()[-1200:], flush=True)
            time.sleep(1800)
    threading.Thread(target=vong, daemon=True, name="ky-thuat-vien").start()


def trang_thai():
    tt = _doc(P_TT, {}) or {}
    return {k: tt.get(k) for k in ("luc", "goi_vi", "doi", "bo", "ly_do", "bao_khach", "loi", "hoan_tac_luc")}
