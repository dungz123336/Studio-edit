# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.3.0 — MÁY CHỦ CÔNG CỤ (MCP, stdio) của Studio cho Claude Code. AI KHÔNG có Bash: mọi việc qua các công cụ có kiểu dưới đây.

Claude Code tự bật tiến trình này (--mcp-config) và truyền môi trường của lượt (STUDIO_VIEC, HO_SO, QUY_TRINH_PHIEU…, STUDIO_V4=1).
Bước máy nặng (đọc video, dựng) chạy trong công cụ và máy TỰ CHỜ (mã 75 = còn chạy → gọi lại) — lúc chờ không tốn token.
Không mang gu: công cụ chỉ đọc, đo, dựng đúng điều AI ghi; luật thẩm mỹ trả về thành SỐ ĐO (kiem.json["do_luong"]), không chặn.
"""
import base64, json, os, re, subprocess, sys, threading, time, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(APP, "v4", "du_an"))
import du_an as DA          # noqa: E402
import cau_v3 as CAU        # noqa: E402
import bam_lang as BAM      # noqa: E402
sys.path.insert(0, os.path.join(APP, "v4", "nao"))
import bo_nao as BN         # noqa: E402  (bộ não hồ sơ: sổ sự kiện, thẻ nhớ, thẻ video)
import yeu_cau as YC        # noqa: E402  (phiếu yêu cầu + nghiệm thu của một video)

PY = sys.executable
DATA = os.path.expanduser(os.environ.get("STUDIO_DATA") or "~/.studio-edit-video")
NHAT_KY = os.path.join(DATA, "mcp-studio.log")
CHO_TOI_DA = int(os.environ.get("STUDIO_CHO_TOI_DA") or 3000)
TIEN_DO = re.compile(r"^\s+\d\d:\d\d:\d\d |^▶ ")
CHO_RE = re.compile(r"^VẪN ĐANG CHẠY \(")


def _log(*x):
    try:
        with open(NHAT_KY, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(v) for v in x) + "\n")
    except OSError:
        pass


# ───────────────────────────── chạy lệnh máy ─────────────────────────────
def _chay(args, cho=True, toi_da_lan=40):
    """chạy `python <args>` ở thư mục app; mã 75 (bước nặng còn chạy) → máy tự gọi lại. → (mã, đầu ra đã bỏ dòng tiến độ)"""
    env = dict(os.environ, PYTHONUTF8="1", STUDIO_CHO_TOI_DA=str(CHO_TOI_DA), STUDIO_V4="1")
    ra = []
    for _ in range(toi_da_lan if cho else 1):
        p = subprocess.run([PY, *args], cwd=APP, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           stdin=subprocess.DEVNULL,            # đường nhập của máy chủ là kênh JSON-RPC — lệnh con KHÔNG được đọc nó
                           creationflags=0x08000000 if os.name == "nt" else 0)
        out = (p.stdout or "") + (("\n" + p.stderr) if p.stderr and p.returncode not in (0, 75) else "")
        ra.append("\n".join(l for l in out.splitlines() if not TIEN_DO.match(l) and not CHO_RE.match(l.strip())))
        if p.returncode != 75:
            return p.returncode, "\n".join(ra).strip()
    return 75, "\n".join(ra).strip() + "\n(máy vẫn đang chạy — gọi lại đúng công cụ này)"


def _con_tro():
    """tệp CON TRỎ của việc (QUY_TRINH_PHIEU2) chứa đường thư mục dự án đang mở — cùng cơ chế với v3/cau_noi.doc_phieu"""
    return (os.environ.get("QUY_TRINH_PHIEU2") or "").strip() or os.path.join(APP, ".phieu2-hien-tai")


def _du_an():
    try:
        d = open(_con_tro(), encoding="utf-8").read().strip()
    except OSError:
        return None
    return d if d and os.path.isfile(os.path.join(d, "phieu.json")) else None


def _can_du_an():
    d = _du_an()
    if not d:
        raise LoiCongCu("chưa có dự án — gọi `mo_du_an` trước (hoặc `tiep_du_an` để làm tiếp một dự án cũ)")
    if not os.path.isfile(os.path.join(d, "du-an.json")):
        DA.ghi(d, CAU.tu_thu_muc(d))                  # dự án 1.2.x / vừa đọc xong → tạo tệp dòng thời gian
    return d


class LoiCongCu(Exception):
    pass


def _gon(d):
    """bản gọn của du-an.json cho AI (bỏ trường nội bộ)"""
    import copy
    x = copy.deepcopy(d)
    for r in x.get("ranh") or []:
        for o in r.get("doan") or []:
            o.pop("_thu_tu", None)
    return x


def _anh(duong):
    """→ nội dung ảnh MCP. Ảnh lớn được thu nhỏ (cạnh dài ≤ 2000 px) để không tràn ngữ cảnh."""
    duong = os.path.abspath(duong)
    if not os.path.isfile(duong):
        raise LoiCongCu(f"không có ảnh {duong}")
    du = open(duong, "rb").read()
    mime = "image/png" if duong.lower().endswith(".png") else "image/jpeg"
    if len(du) > 1_500_000:
        try:
            import cv2, numpy as np
            a = cv2.imdecode(np.frombuffer(du, np.uint8), cv2.IMREAD_COLOR)
            s = 2000 / max(a.shape[:2])
            if s < 1:
                a = cv2.resize(a, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
            du = cv2.imencode(".jpg", a, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes(); mime = "image/jpeg"
        except Exception:
            pass
    return {"type": "image", "data": base64.b64encode(du).decode(), "mimeType": mime}


def _anh_trong(chu):
    """các đường dẫn ảnh (.jpg/.png) có thật xuất hiện trong đầu ra lệnh"""
    ra = []
    for m in re.finditer(r"([A-Za-z]:[\\/][^\s`'\"<>|]+?\.(?:jpg|png)|/[^\s`'\"<>|]+?\.(?:jpg|png))", chu or ""):
        p = m.group(1)
        if os.path.isfile(p) and p not in ra:
            ra.append(p)
    return ra


def _do_luong(d):
    try:
        with open(os.path.join(d, "kiem.json"), encoding="utf-8") as f:
            k = json.load(f)
    except (OSError, ValueError):
        return {}
    return {"do_luong": k.get("do_luong") or [], "canh_bao": [c for c in (k.get("canh_bao") or []) if not c.get("thong_tin")][:30],
            "may_sua": (k.get("may_sua") or [])[:30], "so_do_nghe": next((c.get("so_do") for c in k.get("canh_bao") or [] if c.get("id") == "so_do_nghe"), None)}


# ───────────────────────────── công cụ ─────────────────────────────
def ct_mo_du_an(a):
    vids = [v for v in (a.get("video_chinh") or []) if v]
    if not vids:
        raise LoiCongCu("cần `video_chinh` (một hoặc nhiều clip người nói / video chính — nhiều clip = máy nối thành một video)")
    ten = re.sub(r"[^a-z0-9-]+", "-", (a.get("ten") or os.path.splitext(os.path.basename(vids[0]))[0]).lower()).strip("-")[:40] or "video"
    args = ["v2/st.py", "bat-dau", ten, "--video", *vids, "--ho-so", os.environ.get("HO_SO") or "mac-dinh",
            "--yeu-cau", a.get("yeu_cau") or ""]
    if a.get("phu"):
        args += ["--phu", *a["phu"]]
    if a.get("video_mau"):
        args += ["--mau", a["video_mau"]] + (["--mau-muc", a["muc_giong_mau"]] if a.get("muc_giong_mau") else [])
    if a.get("chinh_mau"):
        args.append("--chinh-mau")
    if a.get("xuat_4k"):
        args.append("--4k")
    if a.get("ngon_ngu"):
        args += ["--ngon-ngu", a["ngon_ngu"]]
    ma, out = _chay(args)
    if ma != 0:
        return [{"type": "text", "text": f"MỞ DỰ ÁN LỖI (mã {ma}):\n{out[-4000:]}"}]
    ma, out = _chay(["v2/st.py", "nhanh", "doc"])
    d = _du_an()
    if ma != 0 or not d:
        return [{"type": "text", "text": f"ĐỌC VIDEO LỖI (mã {ma}):\n{out[-4000:]}"}]
    DA.ghi(d, CAU.tu_thu_muc(d))
    bk_bao, da_bk = "", False
    try:                                      # 1.3.0 (B4–B7): biên kịch cắt thô mặc định — lượt AI ngữ cảnh sạch + mép đặt theo âm học
        import bien_kich as BK
        hs = os.environ.get("HO_SO") or ""
        try:
            # 1.4.2 (L03-7): chủ đề chuẩn hoá (thẻ «cắt» có dấu — lệnh anh t0137 «mối cắt phải êm» — trước không bao giờ tới biên kịch)
            # + đúng phạm vi (thẻ chỉ cho video 0122 không còn áp cho mọi video)
            bn = "\n".join(BN._dong_the(t) for t in BN.doc_the(hs)
                           if BN.chuan_chu_de(t.get("chu_de")) in ("cat", "nhip", "quy_trinh") and BN.the_ap_cho(t, os.path.basename(d or "")))
        except Exception:
            bn = ""
        kq = BK.chay(d, a.get("yeu_cau") or "", bn, os.environ.get("STUDIO_VIEC"), hs)
        if kq.get("ok") and BK.ap_vao_du_an(d, kq["giu"]):
            bk_bao, da_bk = kq["bao"], True
        else:
            bk_bao = f"(Biên kịch cắt thô chưa chạy được: {kq.get('ly_do')} — rãnh video đang giữ theo đề xuất của máy; tự cắt bằng thao tác.)"
    except Exception:
        _log("biên kịch:", traceback.format_exc())
        bk_bao = "(Biên kịch cắt thô lỗi máy — rãnh video đang giữ theo đề xuất của máy; tự cắt bằng thao tác.)"
    if not da_bk:
        try:
            BAM.bam(d, None)                  # mép cắt đề xuất của máy cũng bám chỗ lặng một lần (lúc dựng không dời nữa)
        except Exception as e:
            _log("bam_lang mo_du_an:", e)
    with open(os.path.join(d, "doc", "ho-so-ai.md"), "w", encoding="utf-8") as f:
        f.write(out)
    anh = _anh_trong(out)
    return [{"type": "text", "text": f"DỰ ÁN: {d}\nĐã tạo du-an.json (rãnh video chính = kịch bản cắt thô bên dưới, sửa được bằng thao tác).\n"
                                     f"{bk_bao}\n"
                                     f"Ảnh để xem (gọi `xem_anh`): {json.dumps(anh, ensure_ascii=False)}\n\n══ HỒ SƠ VIDEO ══\n{out}"}]


def ct_tiep_du_an(a):
    d = a.get("du_an")
    if not d or not os.path.isdir(d):
        raise LoiCongCu("cần `du_an` = đường dẫn thư mục dự án có thật (xem `danh_sach_du_an`)")
    if not os.path.isfile(os.path.join(d, "phieu.json")):
        raise LoiCongCu(f"`{d}` không phải thư mục dự án Studio (thiếu phieu.json)")
    with open(_con_tro(), "w", encoding="utf-8") as f:
        f.write(os.path.abspath(d))
    d = _can_du_an()
    return [{"type": "text", "text": f"Đang làm tiếp dự án {d}. du-an.json:\n" + json.dumps(_gon(DA.doc(d)), ensure_ascii=False)}]


def ct_danh_sach_du_an(a):
    goc = os.path.dirname(_du_an() or "") or os.environ.get("STUDIO_DU_AN") or ""
    ds = []
    viec = os.environ.get("STUDIO_VIEC") or ""
    try:
        with open(os.path.join(DATA, "viec", f"{viec}.json"), encoding="utf-8") as f:
            v = json.load(f)
        for x in v.get("du_an") or []:
            ds.append(x if isinstance(x, str) else x.get("duong"))
    except (OSError, ValueError):
        pass
    if not ds and goc and os.path.isdir(goc):
        ds = sorted([os.path.join(goc, x) for x in os.listdir(goc)], key=lambda p: -os.path.getmtime(p))[:10]
    return [{"type": "text", "text": json.dumps({"dang_mo": _du_an(), "du_an": [p for p in ds if p]}, ensure_ascii=False)}]


def ct_doc_du_an(a):
    d = _can_du_an()
    x = {"du_an": d, "du_an_json": _gon(DA.doc(d)), "nguoi_da_sua_tay": DA.ai_sua_gi(d, "nguoi")[-60:]}
    x.update(_do_luong(d))
    return [{"type": "text", "text": json.dumps(x, ensure_ascii=False)}]


def ct_ap_dung_thao_tac(a):
    d = _can_du_an()
    cu = DA.doc(d)
    try:
        moi, so = DA.thuc_hien(d, a.get("ops") or [], boi="ai", ghi_chu=a.get("ghi_chu") or "")
    except DA.LoiKhuon as e:
        return [{"type": "text", "text": f"KHÔNG ÁP (sai khuôn, dự án giữ nguyên): {e}"}]
    bam = 0
    try:
        bam = BAM.bam(d, cu)                  # mép cắt AI vừa đặt theo chữ → chỗ lặng thật gần nhất (≤ 0,3 s)
        if bam:
            moi = DA.doc(d)
    except Exception as e:
        _log("bam_lang:", e)
    tom = [(r["id"], r["loai"], len(r.get("doan") or [])) for r in moi["ranh"]]
    them = f" Máy dời {bam} mép cắt mới về chỗ lặng thật (≤ 0,3 s) — các lớp phía sau dời theo." if bam else ""
    return [{"type": "text", "text": f"Đã áp lô {so} ({len(a.get('ops') or [])} thao tác).{them} Rãnh: {tom}. Gọi `dung` để dựng bản xem."}]


def _nao_sau_nen():
    """1.4.2 (L07-7 — 4 lượt 26/11 nén giữa lượt rồi soi/nghiệm thu/giao khi bộ não chỉ còn trong bản tóm tắt): Claude Code vừa nén ngữ cảnh
    GIỮA lượt (dong_co ghi mốc bo_nao_nap_lai vào việc) → công cụ dựng/giao/nghiệm thu đầu tiên sau đó trả kèm khối bộ não đầy đủ.
    Mỗi lần nén chỉ chèn một lần (mốc đã chèn ghi ở <DATA>/viec/<id>.nao-mcp)."""
    vid = os.environ.get("STUDIO_VIEC") or ""
    data = os.environ.get("STUDIO_DATA") or ""
    hs = _hs()
    if not (vid and data and hs):
        return ""
    try:
        v = json.load(open(os.path.join(data, "viec", vid + ".json"), encoding="utf-8"))
        moc = v.get("bo_nao_nap_lai")
        if not isinstance(moc, (int, float)) or isinstance(moc, bool):
            return ""
        p = os.path.join(data, "viec", vid + ".nao-mcp")
        try:
            da = float(open(p, encoding="utf-8").read().strip() or 0)
        except (OSError, ValueError):
            da = 0.0
        if da >= float(moc):
            return ""
        open(p, "w", encoding="utf-8").write(str(moc))
        return ("[STUDIO] Ngữ cảnh vừa được NÉN giữa lượt — BỘ NÃO KÊNH đầy đủ dưới đây (làm theo khi soi / nghiệm thu / giao):\n"
                + BN.khoi_nap(hs, vid) + "\n---\n")
    except Exception as e:
        _log("nạp lại bộ não sau nén:", e)
        return ""


def ct_dung(a):
    d = _can_du_an()
    if not YC.doc(d):
        return [{"type": "text", "text": "Chưa dựng: video này chưa có PHIẾU YÊU CẦU. Đọc lại tin của người dùng + khối BỘ NÃO KÊNH rồi gọi "
                                         "`yeu_cau_ghi`: mỗi yêu cầu một mục (trích nguyên văn, bạn hiểu là gì, sẽ làm thế nào), kể cả điều bộ não kênh "
                                         "đã dặn có liên quan tới video này. Chỗ nào mơ hồ thì ghi giả định bạn chọn."}]
    ct = CAU.sang_cong_thuc(DA.doc(d))
    if not ct.get("y_do"):
        return [{"type": "text", "text": "Chưa dựng: dự án chưa có `y_do` — ghi ý đồ bằng thao tác {op:'dat', dat:{y_do:{…}}} trước (từ điển công cụ mục y_do)."}]
    with open(os.path.join(d, "cong-thuc.json"), "w", encoding="utf-8") as f:
        json.dump(ct, f, ensure_ascii=False, indent=1)
    t_dung = time.time()
    ma, out = _chay(["v2/st.py", "nhanh", "tron"])
    lan = _dem_lan_dung(d, time.time() - t_dung)   # 1.4.2 (3.5): AI thấy chi phí mỗi lần dựng lại (lam-lai 25/11: 10–22 lần/video)
    do = _do_luong(d)
    if ma == 0:
        try:                                   # % nét chữ của lớp SAU NGƯỜI bị người che (hook chữ sau đầu hay bị che mất chữ chính)
            sys.path.insert(0, os.path.join(APP, "v4", "xem"))
            import khung as _K
            _K.quen(d)
            che = _K.do_che(d)
            if che:
                do["che_sau_nguoi"] = che
        except Exception as e:
            _log("do_che:", e)
    noi = [{"type": "text", "text": _nao_sau_nen() + (f"DỰNG XONG (mã {ma}) — lần dựng thứ {lan['lan']} của video này, lần này {lan['giay']:.0f} s máy "
                                     f"(tổng {lan['tong']:.0f} s). Sửa nhỏ thì gom nhiều sửa vào một lần dựng; soi đúng giây vừa sửa bằng `xem_ban_dung`.\n"
                                     if ma == 0 else f"MÁY CHƯA DỰNG ĐƯỢC (mã {ma}) — sửa đúng lỗi VẬT LÝ / SAI KHUÔN dưới rồi `dung` lại:\n")
                                    + out[-6000:] + "\n\nSỐ ĐO (không chặn — bạn quyết sửa hay giữ, nói rõ lựa chọn cho người dùng; "
                                    "`che_sau_nguoi` = % nét chữ của lớp sau người bị người che ở 3 mốc):\n"
                                    + json.dumps(do, ensure_ascii=False)[:7000]
                                    + "\n\nSỰ THẬT MÁY ĐẾM ĐƯỢC TỪ DỰ ÁN: " + json.dumps(_su_that(d), ensure_ascii=False)
                                    + ("\n\n" + _nghe_lai(d) if ma == 0 else "")
                                    + "\n\n" + YC.tom_tat(d)}]
    if ma == 0 and a.get("kem_anh", True):
        xl = os.path.join(d, "dung", "xem-lai.jpg")
        if os.path.isfile(xl):
            noi.append(_anh(xl))
    return noi


def _dem_lan_dung(d, giay):
    p = os.path.join(d, "dung", "so-lan-dung.json")
    try:
        o = json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        o = {"lan": 0, "tong": 0.0}
    o = {"lan": int(o.get("lan") or 0) + 1, "tong": float(o.get("tong") or 0) + float(giay), "giay": float(giay)}
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        json.dump(o, open(p, "w", encoding="utf-8"))
    except OSError:
        pass
    return o


def ct_giao(a):
    d = _can_du_an()
    hs = _hs()
    ly, st = YC.kiem_giao(d, DA.doc(d), _luc_tin_cuoi(hs), _loi_tu(d))
    nao_ = _nao_sau_nen()
    if nao_:
        return [{"type": "text", "text": nao_ + "CHƯA GIAO — đọc lại bộ não kênh trên (ngữ cảnh vừa nén), kiểm video có trái điều nào không, rồi gọi `giao` lại."}]
    if ly:
        return [{"type": "text", "text": "CHƯA GIAO — phiếu yêu cầu chưa đủ điều kiện:\n- " + "\n- ".join(ly)
                                         + "\n\nSỰ THẬT MÁY ĐẾM ĐƯỢC: " + json.dumps(st, ensure_ascii=False)
                                         + "\n\n" + YC.tom_tat(d) + "\n\nSoi thành phẩm (`xem_ban_dung`) rồi chấm TỪNG mục bằng `nghiem_thu` "
                                         "(đạt phải kèm bằng chứng; chưa đạt thì sửa và `dung` lại). Xong mới `giao`."}]
    # 1.4.2 (2.19 / V11-3): máy ĐO thấy chữ đè mặt ở bản dựng này → AI phải quyết rõ (cố ý thì ghi lý do), không giao lặng lẽ
    try:
        kq_ = json.load(open(os.path.join(d, "kiem.json"), encoding="utf-8"))
        de_mat = [x for x in (kq_.get("do_luong") or []) if isinstance(x, dict) and x.get("id") == "de_mat"]
    except (OSError, ValueError):
        de_mat = []
    if de_mat and not (a.get("chap_nhan_de_mat") is True and str(a.get("ly_do_de_mat") or "").strip()):
        return [{"type": "text", "text": "CHƯA GIAO — máy đo thấy CHỮ ĐÈ MẶT ở bản dựng này:\n- "
                 + "\n- ".join(f"lớp {x.get('lop')} lúc {x.get('t')}s: {x.get('mo_ta', '')[:200]}" for x in de_mat[:8])
                 + "\nNếu CỐ Ý (chữ sau người, khách yêu cầu…) → gọi lại `giao` với `chap_nhan_de_mat: true` và `ly_do_de_mat`. "
                 "Nếu không → đổi vị trí / cỡ lớp rồi `dung` lại."}]
    bao_soat = ""
    if os.environ.get("STUDIO_PHIEN_SOAT", "0") == "1":       # 1.3.0 (C4.4): phiên soát độc lập, ngữ cảnh sạch, trên đúng bản dựng này
        import phien_soat as PS
        try:
            dat, bao_soat, _ = PS.soat(d, hs, os.environ.get("STUDIO_VIEC"), DA.doc(d), _loi_tu(d), YC.tom_tat(d), BN.khoi_nap(hs), st)
        except Exception:
            _log("phiên soát:", traceback.format_exc())
            dat, bao_soat = True, "(Phiên soát lỗi máy — giao không qua soát.)"
        if not dat:
            return [{"type": "text", "text": "CHƯA GIAO — " + bao_soat}]
    ma, out = _chay(["v2/st.py", "nhanh", "giao", "--bia", str(a.get("bia") or 1)])
    if ma == 0:
        try:
            _ghi_the_video(d, hs, st)
        except Exception as e:
            _log("thẻ video:", traceback.format_exc())
    if ma == 0:
        try:                                   # chuẩn bị sẵn xem trước cho trình chỉnh sửa (nền, ưu tiên thấp) — bấm mở là phát mượt
            sys.path.insert(0, os.path.join(APP, "v4", "xem"))
            import lam_nong
            lam_nong.bat_nen(d, PY)
        except Exception as e:
            _log("lam_nong:", e)
    return [{"type": "text", "text": ("ĐÃ GIAO.\n" if ma == 0 else f"GIAO LỖI (mã {ma}):\n") + out[-3000:]
                                     + ("\n\n" + bao_soat if bao_soat else "")}]


def ct_xem_anh(a):
    ds = a.get("duong") if isinstance(a.get("duong"), list) else [a.get("duong")]
    return [_anh(p) for p in ds[:8] if p]


def ct_xem_khung(a):
    _can_du_an()
    args = ["v2/st.py", "nhanh", "khung", "--tu", str(a["tu"]), "--den", str(a["den"])]
    if a.get("fps"):
        args += ["--fps", str(a["fps"])]
    if a.get("o_lon"):
        args.append("--o-lon")
    if a.get("nguon") is not None:
        args += ["--nguon", str(a["nguon"])]
    ma, out = _chay(args)
    anh = _anh_trong(out)
    return [{"type": "text", "text": out[-1500:]}] + [_anh(p) for p in anh[:4]]


def _ffmpeg():
    try:
        sys.path.insert(0, os.path.join(APP, "v3"))
        import chung
        return chung.duong("ffmpeg")
    except Exception:
        return "ffmpeg"


def ct_xem_ban_dung(a):
    """1.3.0: soi THÀNH PHẨM vừa dựng ở các giây THÀNH PHẨM bất kỳ (hook 3 giây đầu, mối cắt, lớp vừa sửa) — ảnh xem lại 8 khung không đủ"""
    import cv2, numpy as np
    d = _can_du_an()
    tp = os.path.join(d, "dung", "thanh-pham.mp4")
    if not os.path.isfile(tp):
        raise LoiCongCu("chưa có thành phẩm — gọi `dung` trước")
    giay = [float(x) for x in (a.get("giay") or [])][:12]
    if not giay:
        raise LoiCongCu("cần `giay` = danh sách giây thành phẩm (tối đa 12)")
    o = []
    for t in giay:
        try:                                      # ffmpeg của Studio (v3/chung — cùng bản dùng để dựng), có trần thời gian: treo không giữ AI chờ
            r = subprocess.run([_ffmpeg(), "-nostdin", "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", tp, "-frames:v", "1", "-vf", "scale=360:-2",
                                "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, stdin=subprocess.DEVNULL, timeout=60,
                               creationflags=0x08000000 if os.name == "nt" else 0)
        except subprocess.TimeoutExpired:
            _log("xem_ban_dung: ffmpeg quá 60 s ở giây", t)
            continue
        im = cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR) if r.stdout else None
        if im is None:
            continue
        cv2.rectangle(im, (0, 0), (110, 34), (0, 0, 0), -1)
        cv2.putText(im, f"{t:.2f}s", (6, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 210, 255), 2)
        o.append(im)
    if not o:
        raise LoiCongCu("không lấy được khung nào (giây ngoài thời lượng?)")
    h = max(x.shape[0] for x in o)
    o = [cv2.copyMakeBorder(x, 0, h - x.shape[0], 0, 4, cv2.BORDER_CONSTANT) for x in o]
    hang = [np.hstack(o[i:i + 4] + [np.zeros_like(o[0])] * (4 - len(o[i:i + 4]))) for i in range(0, len(o), 4)]
    p = os.path.join(d, "dung", "soi-ban-dung.jpg")
    cv2.imwrite(p, np.vstack(hang), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return [{"type": "text", "text": f"Thành phẩm tại {giay} (giây thành phẩm):"}, _anh(p)]


def ct_xem_mau(a):
    ma, out = _chay(["v2/st.py", "nhanh", "mau", "--id", str(a["id"])])
    return [{"type": "text", "text": out[-1500:]}] + [_anh(p) for p in _anh_trong(out)[:3]]


def ct_mat_na(a):
    _can_du_an()
    args = ["v2/st.py", "nhanh", "mat-na"] + (["--luc", str(a["luc"])] if a.get("luc") else [])
    ma, out = _chay(args)
    return [{"type": "text", "text": out[-1500:]}] + [_anh(p) for p in _anh_trong(out)[:3]]


def ct_broll(a):
    _can_du_an()
    ma, out = _chay(["v2/st.py", "nhanh", "broll", *(a.get("duong") or [])])
    return [{"type": "text", "text": out[-6000:]}] + [_anh(p) for p in _anh_trong(out)[:3]]


def ct_tra_kho(a):
    args = ["v2/st.py", "kho"] + [str(x) for x in (a.get("loai"), a.get("nghia")) if x]
    ma, out = _chay(args, cho=False)
    return [{"type": "text", "text": out[-6000:]}]


def ct_kieu_chu(a):
    args = ["scripts/kieu_chu.py", "v3", str(a["ma"]), "|".join(a.get("dong") or [])] + (["--khung", a["khung"]] if a.get("khung") else [])
    ma, out = _chay(args, cho=False)
    return [{"type": "text", "text": out[-6000:]}]


def ct_giong_noi(a):
    lenh = a.get("lenh")
    if lenh not in ("trang-thai", "voices", "tao", "clone", "tai", "viec-cho"):
        raise LoiCongCu("lenh: trang-thai | voices | tao | clone | tai | viec-cho")
    args = ["scripts/giong_noi.py", lenh]
    if a.get("loi"):
        d = _du_an() or os.path.join(DATA, "giong-tam"); os.makedirs(d, exist_ok=True)
        p = os.path.join(d, f"loi-doc-{int(time.time())}.txt")
        with open(p, "w", encoding="utf-8") as f:
            f.write(a["loi"])
        args += ["--tep-loi", p]
    for k, c in (("mau", "--mau"), ("voice", "--voice"), ("ra", "--ra")):
        if a.get(k) is not None:
            args += [c, str(a[k])]
    if lenh == "tai" and a.get("ma_viec"):
        args.append(str(a["ma_viec"]))
    ma, out = _chay(args, cho=False)
    return [{"type": "text", "text": out[-4000:]}]


def _hs():
    hs = os.environ.get("HO_SO") or ""
    if not re.fullmatch(r"[\w.-]{1,80}", hs):
        raise LoiCongCu("không rõ hồ sơ kênh của việc này")
    return hs


def _loi_tu(d):
    try:
        with open(os.path.join(d, "doc", "loi.json"), encoding="utf-8") as f:
            return (json.load(f) or {}).get("tu") or []
    except (OSError, ValueError):
        return []


def _su_that(d):
    return YC.su_that(DA.doc(d), _loi_tu(d))


def _luc_tin_cuoi(hs):
    """lúc khách nhắn tin gần nhất ở VIỆC này (từ sổ sự kiện) — phiếu yêu cầu phải mới hơn mốc đó"""
    viec = os.environ.get("STUDIO_VIEC") or ""
    try:
        return max((float(sk.get("luc") or 0) for sk in BN.doc_su_kien(hs, loai="tin_khach", viec=viec)), default=0.0) if viec else 0.0
    except BN.LoiBoNao:
        return 0.0


def _sua_tay_du_an(d):
    """khách TỰ SỬA TAY những trường nào trong trình chỉnh sửa của dự án này (mọi trường, không lọc) → ({trường: số lần}, {trường: giá trị cuối})"""
    dem, gt = {}, {}
    try:
        for dong in open(os.path.join(d, "thao-tac.jsonl"), encoding="utf-8"):
            try:
                lo = json.loads(dong)
            except ValueError:
                continue
            if lo.get("boi") != "nguoi" or lo.get("hoan_tac_lo"):
                continue
            for op in lo.get("ops") or []:
                for k, v in (op.get("dat") or {}).items():
                    kk = re.sub(r"\.\d+(\.|$)", r".*\1", k)
                    dem[kk] = dem.get(kk, 0) + 1
                    gt[kk] = json.dumps(v, ensure_ascii=False)[:80]
    except OSError:
        pass
    return dem, gt


def _ghi_the_video(d, hs, st=None):
    """THẺ VIDEO do máy ghi lúc giao — từ số liệu thật của du-an.json + phiếu yêu cầu, không dùng lời kể của AI"""
    da = DA.doc(d)
    ph = YC.doc(d) or {"muc": []}
    dem, gt = _sua_tay_du_an(d)
    nguon = []
    for n in da.get("nguon") or []:
        p_ = n.get("duong") if isinstance(n, dict) else n
        if p_:
            nguon.append(str(p_))
    BN.ghi_the_video(hs, os.path.basename(d.rstrip("\\/")), du_an=os.path.abspath(d), viec=os.environ.get("STUDIO_VIEC") or None,
                     luc_giao=time.time(), dai=(st or YC.su_that(da)).get("dai_giay"), da_dung=st or YC.su_that(da),
                     yeu_cau=[{k: m.get(k) for k in ("id", "nguon", "nguyen_van", "hieu_la", "trang_thai", "chung") if m.get(k)} for m in ph["muc"]],
                     nghiem_thu=YC.dem(d), nguon=nguon, sua_tay=dem or None, sua_tay_gia_tri=gt or None,
                     y_do=(json.dumps(da.get("y_do"), ensure_ascii=False)[:3000] if da.get("y_do") else None))
    BN.ghi_su_kien(hs, "giao", os.path.basename(d.rstrip("\\/")), viec=os.environ.get("STUDIO_VIEC") or None, du_an=os.path.abspath(d),
                   nghiem_thu=YC.dem(d))


def _nghe_lai(d):
    """1.3.0 (B6): máy nghe lại thành phẩm vừa dựng (tiến trình riêng — nạp bộ nghe chữ không làm kẹt máy chủ công cụ)"""
    ma, out = _chay(["v4/ai/nghe_lai.py", d], toi_da_lan=3)
    return out[-3500:] if out else f"(Nghe lại thành phẩm không chạy được, mã {ma}.)"


def _doc_txt(p, n=None):
    try:
        t = open(p, encoding="utf-8").read()
        return t if n is None else t[:n]
    except OSError:
        return ""


def _font_da_dung(hs, n=4):
    """font THẬT các video gần nhất của kênh đã dựng (ke-hoach.json: bảng font đã giải) — nguồn đúng hơn quyết định viết từ video đầu"""
    goc = os.environ.get("STUDIO_DU_AN") or os.path.dirname(_du_an() or "") or ""
    ds = []
    try:
        for x in sorted(os.listdir(goc), reverse=True):
            d = os.path.join(goc, x)
            kh = os.path.join(d, "ke-hoach.json")
            if os.path.isfile(kh) and os.path.isfile(os.path.join(d, "dung", "thanh-pham.mp4")):
                k = json.load(open(kh, encoding="utf-8"))
                if k.get("ho_so") == hs:
                    f = {v: os.path.basename(str(p)) for v, p in (k.get("font") or {}).items() if p}
                    lf = sorted({str((l.get("kieu_dang") or {}).get("font") or "") for l in k.get("lop") or []} - {""})
                    ds.append(f"- {x}: font theo vai {f}; font lớp ghi {lf}")
            if len(ds) >= n:
                break
    except (OSError, ValueError):
        pass
    return ds


def ct_bo_nao_doc(a):
    """BỘ NÃO KÊNH bản đầy đủ (máy đã nạp ở đầu phiên; gọi lại khi cần đọc lại sau một phiên dài)"""
    hs = _hs()
    phan = [BN.khoi_nap(hs, os.environ.get("STUDIO_VIEC"))]
    fd = _font_da_dung(hs)
    if fd:
        phan.append("══ FONT THẬT CỦA CÁC VIDEO ĐÃ GIAO GẦN NHẤT ══\n" + "\n".join(fd))
    q = _doc_txt(os.path.join(BN.thu_muc_ho_so(hs), "quyet-dinh.json")) or "(kênh chưa có quyet-dinh.json)"
    phan.append(f"══ GIÁ TRỊ DỰNG MẶC ĐỊNH CỦA KÊNH (quyet-dinh.json) ══\n{q}")
    d = _du_an()
    if d:
        phan.append(YC.tom_tat(d))
    return [{"type": "text", "text": "\n\n".join(phan)}]


_NGUON_CAN_SK = {"khach_noi": "tin_khach", "du_lieu_cu": "du_lieu_cu"}


def ct_bo_nao_ghi(a):
    """ghi thẻ nhớ + phân loại tin khách + từ riêng. Máy kiểm khuôn; thẻ «khách nói» phải trỏ tới một TIN KHÁCH có thật trong sổ sự kiện."""
    hs = _hs()
    the, xu_ly, tu = a.get("the") or [], a.get("xu_ly") or [], a.get("tu_rieng") or []
    if not (the or xu_ly or tu):
        raise LoiCongCu("cần ít nhất một trong `the`, `xu_ly`, `tu_rieng`")
    can = {str(x) for t in the if isinstance(t, dict) for x in (t.get("su_kien") or [])} | {str(x.get("su_kien")) for x in xu_ly if isinstance(x, dict)}
    try:
        sk = BN.su_kien_theo_id(hs, can)
    except BN.LoiBoNao as e:
        raise LoiCongCu(str(e))
    vid_ = os.environ.get("STUDIO_VIEC") or ""
    khac = [k for k, x in sk.items() if vid_ and x.get("viec") and x.get("viec") != vid_]
    if khac:                                     # 1.4.2 (L07-12): tin của việc khác do thủ thư / việc đó phân loại — tránh thẻ trùng
        raise LoiCongCu(f"sự kiện {', '.join(khac[:5])} thuộc VIỆC KHÁC — không phân loại / viết thẻ từ tin của việc khác")
    ma_moi, noi = [], []
    for i, t in enumerate(the):
        try:
            if not isinstance(t, dict):
                raise BN.LoiBoNao("thẻ phải là object")
            can_loai = _NGUON_CAN_SK.get(t.get("nguon") or "ai_quan_sat")
            if can_loai and not any((sk.get(str(x)) or {}).get("loai") == can_loai for x in (t.get("su_kien") or [])):
                raise BN.LoiBoNao(f"thẻ nguồn `{t.get('nguon')}` cần `su_kien` = mã sự kiện loại {can_loai} có thật (mã [sk-…] in trong khối bộ não "
                                  "hoặc trong tin của người dùng). Điều do bạn tự suy ra thì dùng nguồn `ai_quan_sat`.")
            moi = BN.ghi_the(hs, t, thay=t.get("thay"))
        except BN.LoiBoNao as e:
            return [{"type": "text", "text": f"Đã ghi {len(ma_moi)} thẻ đầu {ma_moi}. Thẻ thứ {i + 1} SAI KHUÔN, CHƯA ghi: {e}\n"
                                             f"Sửa rồi gửi lại CHỈ từ thẻ thứ {i + 1} trở đi (kèm `xu_ly`, `tu_rieng` nếu có)."}]
        ma_moi.append(moi["id"])
        if moi["nguon"] != "ai_quan_sat":
            noi.append(f"«Em đã nhớ cho kênh: {moi['dieu']}» ({BN._dong_pham_vi(moi['pham_vi'])})")
    xong = 0
    for x in xu_ly:
        if not isinstance(x, dict) or not x.get("su_kien"):
            continue
        kq = x.get("kq")
        tm = x.get("the")
        e0 = sk.get(str(x["su_kien"])) or {}
        if e0.get("viec") and e0.get("viec") != (os.environ.get("STUDIO_VIEC") or e0.get("viec")):
            continue                                  # tin của VIỆC KHÁC (chạy song song) — thủ thư nền phân loại, tránh thẻ trùng
        if isinstance(tm, int) and 1 <= tm <= len(ma_moi):          # số thứ tự thẻ trong chính lần gọi này
            tm = ma_moi[tm - 1]
        try:
            if kq == "da_co" and tm:
                BN.xac_nhan_lai(hs, str(tm))
            r = BN.danh_dau_xu_ly(hs, str(x["su_kien"]), kq, the=str(tm) if tm else None, ly_do=x.get("ly_do") or "")
        except BN.LoiBoNao as e:
            return [{"type": "text", "text": f"Đã ghi thẻ {ma_moi}, đã phân loại {xong} tin. Mục `xu_ly` cho {x.get('su_kien')} SAI: {e}"}]
        xong += 1 if r else 0
        e_ = sk.get(str(x["su_kien"])) or {}
        vd = x.get("video") or (os.path.basename(str(e_.get("du_an"))) if e_.get("du_an") else None)
        if vd and e_.get("loai") == "tin_khach":
            try:
                if BN.doc_the_video(hs, vd):
                    BN.ghi_the_video(hs, vd, chua_ung=(bool(x["chua_ung"]) if "chua_ung" in x else None),
                                     them_gop_y={"su_kien": e_["id"], "ngay": e_.get("ngay"), "noi_dung": e_.get("noi_dung")})
            except BN.LoiBoNao:
                pass
    for x in tu:
        if isinstance(x, dict) and x.get("tu"):
            try:
                BN.ghi_tu_rieng(hs, x["tu"], x.get("nghe_nham"), x.get("ghi_chu") or "")
            except BN.LoiBoNao as e:
                raise LoiCongCu(str(e))
    con = len(BN.cho_xu_ly(hs, os.environ.get("STUDIO_VIEC")))
    return [{"type": "text", "text": f"Đã ghi {len(ma_moi)} thẻ {ma_moi}, phân loại {xong} tin, {len(tu)} từ riêng. Tin của việc này còn chờ phân loại: {con}."
                                     + ("\nNói lại cho người dùng (mỗi điều một dòng):\n" + "\n".join(noi) if noi else "")}]


def ct_bo_nao_tim(a):
    hs = _hs()
    try:
        r = BN.tim(hs, tu=a.get("tu"), chu_de=a.get("chu_de"), video=a.get("video"), loai=a.get("loai") or "the",
                   trang=a.get("trang") or 1, moi_trang=a.get("moi_trang") or 30)
    except BN.LoiBoNao as e:
        raise LoiCongCu(str(e))
    dau = f"{r['tong']} mục, trang {r['trang']}/{r['so_trang']}" + (f" — còn trang sau: gọi lại với `trang`: {r['trang'] + 1}" if r["trang"] < r["so_trang"] else "")
    return [{"type": "text", "text": dau + "\n" + json.dumps(r["muc"], ensure_ascii=False)}]


def ct_yeu_cau_ghi(a):
    d = _can_du_an()
    try:
        ph = YC.ghi(d, a.get("muc"), a.get("mo_ho"))
    except YC.LoiPhieu as e:
        raise LoiCongCu(f"PHIẾU SAI KHUÔN (chưa ghi): {e}")
    return [{"type": "text", "text": "Đã ghi phiếu yêu cầu.\n" + YC.tom_tat(d) + "\n\nMục đếm được (số bìa, B-roll, tách người, kiểu chuyển cảnh, "
                                     "phụ đề, nhạc) nên khai `kiem_may` để máy đối chiếu lúc giao. Phiếu này hiện cho người dùng thấy."}]


def ct_nghiem_thu(a):
    d = _can_du_an()
    try:
        YC.cham(d, a.get("ket_qua"), a.get("giu_mep"))
    except YC.LoiPhieu as e:
        raise LoiCongCu(f"NGHIỆM THU SAI KHUÔN (chưa ghi): {e}")
    ly, st = YC.kiem_giao(d, DA.doc(d), _luc_tin_cuoi(_hs()), _loi_tu(d))
    return [{"type": "text", "text": "Đã ghi nghiệm thu.\n" + YC.tom_tat(d) + "\n\nSỰ THẬT MÁY ĐẾM ĐƯỢC: " + json.dumps(st, ensure_ascii=False)
                                     + ("\n\nCÒN CHẶN GIAO:\n- " + "\n- ".join(ly) if ly else "\n\nĐủ điều kiện `giao`.")}]


def ct_so_kenh_doc(a):          # tên cũ của 1.3.0 v11 — phiên cũ nối lại vẫn gọi được
    return ct_bo_nao_doc(a)


def ct_so_kenh_ghi(a):          # tên cũ: nội dung ghi thành MỘT thẻ (nguồn AI nhận xét nếu không trỏ được tới tin khách)
    nd = (a.get("noi_dung") or "").strip()
    if not nd:
        raise LoiCongCu("cần `noi_dung`")
    return ct_bo_nao_ghi({"the": [{"dieu": nd, "nguon": "ai_quan_sat"}]})


def ct_dat_quyet_dinh_kenh(a):
    d = _can_du_an()
    qd = a.get("quyet_dinh")
    if not isinstance(qd, dict) or not qd:
        raise LoiCongCu("cần `quyet_dinh` = object đủ khuôn (khuôn in trong hồ sơ video khi kênh chưa có quyết định)")
    with open(os.path.join(d, "quyet-dinh-kenh.json"), "w", encoding="utf-8") as f:
        json.dump(qd, f, ensure_ascii=False, indent=1)
    return [{"type": "text", "text": "Đã ghi quyet-dinh-kenh.json vào dự án — máy kiểm khuôn và lưu cho cả kênh ở lần `dung` tới."}]


def ct_bao_thieu_kha_nang(a):
    mo = (a.get("mo_ta") or "").strip()[:2000]
    x = {"luc": time.time(), "viec": os.environ.get("STUDIO_VIEC"), "mo_ta": mo, "nguoi_dung_xin": (a.get("nguoi_dung_xin") or "")[:500]}
    try:
        with open(os.path.join(DATA, "thieu-kha-nang.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
        sys.path.insert(0, os.path.join(APP, "scripts"))
        import bao_loi
        bao_loi.ghi("thieu_kha_nang", mo, buoc="v4.bao_thieu_kha_nang")
    except Exception as e:
        _log("bao_thieu_kha_nang:", e)
    return [{"type": "text", "text": "Đã ghi nhận để nhà sản xuất bổ sung. Nói người dùng: Studio chưa làm được việc này, kèm cách làm thay nếu có."}]


def ct_huy_buoc(a):
    ma, out = _chay(["v2/st.py", "nhanh", "huy-buoc"], cho=False)
    return [{"type": "text", "text": out[-1500:]}]


_O = {"type": "object"}
CONG_CU = [
    ("mo_du_an", ct_mo_du_an, "Mở dự án cho video MỚI: máy đọc video (nghe lời, mặt, khung, cắt đề xuất) — chờ vài phút, không tốn lượt — rồi trả HỒ SƠ VIDEO (lời theo giây, mặt, quyết định kênh, TỪ ĐIỂN CÔNG CỤ, ảnh cần xem). Bạn quyết tệp nào là video chính / B-roll / mẫu theo lời người dùng.",
     {"type": "object", "required": ["video_chinh", "yeu_cau"], "properties": {
         "video_chinh": {"type": "array", "items": {"type": "string"}, "description": "clip người nói / video chính (nhiều clip = nối thành một video)"},
         "phu": {"type": "array", "items": {"type": "string"}, "description": "B-roll / quay màn hình (đặt lên, không nối)"},
         "video_mau": {"type": "string"}, "muc_giong_mau": {"type": "string", "enum": ["sat", "lay_y", "tham_khao"]},
         "chinh_mau": {"type": "boolean", "description": "CHỈ khi người dùng xin chỉnh màu video"}, "xuat_4k": {"type": "boolean"},
         "ngon_ngu": {"type": "string", "description": "bỏ = tiếng Việt"}, "ten": {"type": "string"}, "yeu_cau": {"type": "string", "description": "lời người dùng nguyên văn"}}}),
    ("tiep_du_an", ct_tiep_du_an, "Làm tiếp một dự án đã có (video cũ trong chat này) — trạng thái đầy đủ nằm trong du-an.json của nó.",
     {"type": "object", "required": ["du_an"], "properties": {"du_an": {"type": "string"}}}),
    ("danh_sach_du_an", ct_danh_sach_du_an, "Các dự án của chat này (mới nhất trước) + dự án đang mở.", _O),
    ("doc_du_an", ct_doc_du_an, "Đọc du-an.json hiện tại (rãnh, đoạn, trường dự án) + chỗ NGƯỜI DÙNG đã sửa tay (đừng phá lại) + số đo lần dựng gần nhất.", _O),
    ("ap_dung_thao_tac", ct_ap_dung_thao_tac,
     "Sửa dòng thời gian bằng thao tác (tất cả hoặc không). op: them_ranh{ranh:{id,loai video|chu|do_hoa|hinh|web|am}} · xoa_ranh{id} · "
     "them_doan{ranh,doan} · sua_doan{id,dat:{'duong.cham':gia_tri|null}} · xoa_doan{id} · tach_doan{id,t} · dat{dat:{truong_du_an:gia_tri}}. "
     "Đoạn lớp = lớp của TỪ ĐIỂN CÔNG CỤ (kieu, noi_dung, kieu_dang, vi_tri, anim, z, am, ne_mat, sau_nguoi…) nhưng dùng t (giây thành phẩm bắt đầu) + dai (giây) thay t0/t1. "
     "Đoạn video chính: {nguon, vao (giây gốc), dai, t}. Đoạn âm: {loai nhac|nhac_them|sfx|loi_doc, am:{trường gốc}, t, dai}. "
     "Nhạc nền, nhạc thêm, SFX, lời đọc LUÔN là đoạn của rãnh am (người thấy và sửa được trên dòng thời gian) — am_chung chỉ cho thiết lập chung (né giọng, mức tổng…). "
     "Trường dự án: y_do, phong_cach, phu_de, camera, chuyen_canh, nen_moi, bia, mau_video, xuat, nhip, cat_tu_dong, am_chung.",
     {"type": "object", "required": ["ops"], "properties": {"ops": {"type": "array", "items": {"type": "object", "required": ["op"]}},
                                                             "ghi_chu": {"type": "string"}}}),
    ("dung", ct_dung, "Dựng bản xem từ du-an.json (máy tự chờ, không tốn lượt). Trả đầu ra máy + SỐ ĐO (che mặt, chồng chữ, đọc kịp, âm…) + ảnh xem-lai 8 khung. Chỉ lỗi vật lý / sai khuôn mới chặn.",
     {"type": "object", "properties": {"kem_anh": {"type": "boolean"}}}),
    ("giao", ct_giao, "Giao video + bìa ra thư mục giao của người dùng. Máy chỉ giao khi phiếu yêu cầu đã nghiệm thu đủ từng mục (`nghiem_thu`).", {"type": "object", "properties": {"bia": {"type": "integer"}, "chap_nhan_de_mat": {"type": "boolean"}, "ly_do_de_mat": {"type": "string"}}}),
    ("xem_anh", ct_xem_anh, "Xem ảnh (bảng khung, bìa, xem-lai, bản đồ nghe, bảng mẫu…) theo đường dẫn — tối đa 8 ảnh một lần.",
     {"type": "object", "required": ["duong"], "properties": {"duong": {"type": "array", "items": {"type": "string"}}}}),
    ("xem_khung", ct_xem_khung, "Soi kỹ một đoạn video gốc: ảnh các khung từ giây `tu` tới `den` (giây GỐC).",
     {"type": "object", "required": ["tu", "den"], "properties": {"tu": {"type": "number"}, "den": {"type": "number"}, "fps": {"type": "number"},
                                                                    "o_lon": {"type": "boolean"}, "nguon": {"type": "string"}}}),
    ("xem_ban_dung", ct_xem_ban_dung, "Soi THÀNH PHẨM vừa dựng ở các giây thành phẩm bạn chọn (hook 3 giây đầu, mối cắt, lớp vừa sửa) — tối đa 12 giây một lần.",
     {"type": "object", "required": ["giay"], "properties": {"giay": {"type": "array", "items": {"type": "number"}}}}),
    ("xem_mau", ct_xem_mau, "Xem kỹ một mẫu đồ hoạ (id mau.<…>).", {"type": "object", "required": ["id"], "properties": {"id": {"type": "string"}}}),
    ("mat_na", ct_mat_na, "Ảnh mặt nạ tách người (trước khi đặt lớp sau người / nền mới).", {"type": "object", "properties": {"luc": {"type": "string"}}}),
    ("quet_broll", ct_broll, "Quét thêm B-roll / thư mục tư liệu chưa có trong hồ sơ → bảng khung để chọn giây.",
     {"type": "object", "required": ["duong"], "properties": {"duong": {"type": "array", "items": {"type": "string"}}}}),
    ("tra_kho", ct_tra_kho, "Tra kho tài nguyên theo nghĩa / tính chất tiếng (loai: nhac|sfx|font|nen|icon|video|lut|anh).",
     {"type": "object", "required": ["loai"], "properties": {"loai": {"type": "string"}, "nghia": {"type": "string"}}}),
    ("kieu_chu", ct_kieu_chu, "Định nghĩa kiểu chữ người dùng ghim từ Kho (mã kiểu) → JSON lớp khoi.",
     {"type": "object", "required": ["ma"], "properties": {"ma": {"type": "string"}, "dong": {"type": "array", "items": {"type": "string"}}, "khung": {"type": "string"}}}),
    ("giong_noi", ct_giong_noi, "Giọng nói AI (aizening, hạn mức của người dùng): trang-thai | voices | tao (loi + voice) | clone (loi + mau = tệp giọng mẫu) | tai (ma_viec) | viec-cho.",
     {"type": "object", "required": ["lenh"], "properties": {"lenh": {"type": "string"}, "loi": {"type": "string"}, "mau": {"type": "string"},
                                                              "voice": {"type": "integer"}, "ra": {"type": "string"}, "ma_viec": {"type": "string"}}}),
    ("bo_nao_doc", ct_bo_nao_doc, "Đọc lại BỘ NÃO KÊNH bản đầy đủ: mọi điều khách đã dặn / đã chê còn hiệu lực, từ riêng, chỗ khách tự sửa tay, "
     "lịch sử video (yêu cầu, nghiệm thu, góp ý), tin khách chưa phân loại, giá trị dựng mặc định + phiếu yêu cầu của video đang làm. "
     "Máy đã nạp khối này ở đầu phiên — gọi lại khi phiên dài và bạn cần đọc lại.", _O),
    ("bo_nao_ghi", ct_bo_nao_ghi,
     "Ghi vào bộ não kênh. MỌI tin của người dùng (có mã [sk-…]) phải được phân loại trong `xu_ly`: kq = the (lời dặn / lời chê về CÁCH LÀM → "
     "thành thẻ cho cả kênh, kèm `the` = số thứ tự thẻ trong lần gọi này hoặc mã thẻ) | da_co (đã có thẻ đúng ý đó — kèm mã thẻ) | chi_video "
     "(chỉ thuộc nội dung video này: đổi một chữ, một con số, một cảnh) | khong_gop_y (câu hỏi, lời chào, giao việc không kèm ý nào về cách làm). "
     "Thẻ: {dieu, nguyen_van (đúng lời khách), chu_de, pham_vi {kieu: kenh|loai_video|video, gia_tri}, nguon: khach_noi|sua_tay|video_mau|ai_quan_sat, "
     "loai: gu|loi_da_gap (khách chê vì máy/AI làm SAI kỹ thuật, không phải gu), su_kien: [mã sk], thay: [mã thẻ cũ bị điều này thay]}. "
     "Điều bạn tự suy ra chỉ được ghi nguồn `ai_quan_sat` (không ràng buộc ai). `xu_ly[].chua_ung` = true khi tin đó cho thấy khách chưa ưng video. "
     "`tu_rieng`: [{tu, nghe_nham[]}] tên riêng / thuật ngữ kênh hay nói. Sau khi ghi, nói lại cho người dùng một dòng mỗi điều đã nhớ.",
     {"type": "object", "properties": {
         "the": {"type": "array", "items": {"type": "object", "required": ["dieu"]}},
         "xu_ly": {"type": "array", "items": {"type": "object", "required": ["su_kien", "kq"]}},
         "tu_rieng": {"type": "array", "items": {"type": "object", "required": ["tu"]}}}}),
    ("bo_nao_tim", ct_bo_nao_tim, "Tra bộ não kênh (chia trang, không cắt): loai = the (mọi thẻ, kể cả đã bị thay / đã gỡ) | su_kien (tin khách gốc, "
     "lần giao…) | video (thẻ từng video: yêu cầu, đã dùng gì, góp ý, đường dẫn nguồn — dùng để lấy lại video / cảnh cũ của kênh làm tư liệu). "
     "Lọc: tu (từ khoá), chu_de, video (mã dự án), trang.",
     {"type": "object", "properties": {"loai": {"type": "string", "enum": ["the", "su_kien", "video"]}, "tu": {"type": "string"},
                                       "chu_de": {"type": "string"}, "video": {"type": "string"}, "trang": {"type": "integer"}}}),
    ("yeu_cau_ghi", ct_yeu_cau_ghi,
     "LẬP / CẬP NHẬT PHIẾU YÊU CẦU của video đang làm (bắt buộc trước khi `dung`; khách nhắn thêm thì cập nhật). `muc`: mỗi yêu cầu một mục "
     "{id? (có = sửa mục cũ), nguon: tin|bo_nao|ai, nguyen_van (đúng lời khách — bắt buộc với nguồn tin), the (mã thẻ — với nguồn bo_nao), "
     "hieu_la (bạn hiểu là gì, cụ thể, kiểm được), se_lam, gia_dinh?, kiem_may? {loai: so_bia|so_broll|tach_nguoi|so_kieu_chuyen_canh|phu_de|nhac|"
     "so_chu_sau_nguoi, muon: số hoặc true/false}}. `mo_ho`: [{cau, gia_dinh}] chỗ lời khách hiểu được nhiều cách + cách bạn chọn. "
     "Tách TỪNG ý của khách thành mục riêng; không gộp, không bỏ ý nào; không thêm yêu cầu khách không nói (ý của riêng bạn ghi nguồn `ai`).",
     {"type": "object", "required": ["muc"], "properties": {"muc": {"type": "array", "items": {"type": "object", "required": ["hieu_la"]}},
                                                             "mo_ho": {"type": "array", "items": {"type": "object"}}}}),
    ("nghiem_thu", ct_nghiem_thu,
     "Chấm TỪNG mục của phiếu yêu cầu trước khi giao: ket_qua = [{id, trang_thai: dat|khong_lam_duoc|da_hoi|khach_rut, chung}]. `dat` phải kèm "
     "bằng chứng bạn ĐÃ SOI (giây thành phẩm, ảnh, số đo); còn lại kèm lý do. Máy đối chiếu mục đếm được với dự án và chặn `giao` khi thiếu mục.",
     {"type": "object", "required": ["ket_qua"], "properties": {"ket_qua": {"type": "array", "items": {"type": "object", "required": ["id", "trang_thai", "chung"]}},
                                                                 "giu_mep": {"type": "array", "description": "mối cắt máy nghe lại báo lỗi vật lý mà bạn GIỮ: [{giay, ly_do}] — chỉ khi đã nghe/soi và chắc là không lỗi, hoặc không còn cách cắt sạch",
                                                                             "items": {"type": "object", "required": ["giay", "ly_do"]}}}}),
    ("dat_quyet_dinh_kenh", ct_dat_quyet_dinh_kenh, "Ghi giá trị dựng mặc định của kênh (quyet-dinh-kenh.json, đủ khuôn) — máy lưu cho cả kênh ở lần dựng tới.",
     {"type": "object", "required": ["quyet_dinh"], "properties": {"quyet_dinh": {"type": "object"}}}),
    ("bao_thieu_kha_nang", ct_bao_thieu_kha_nang, "Người dùng xin việc Studio chưa làm được → ghi lại cho nhà sản xuất (không phải lỗi máy).",
     {"type": "object", "required": ["mo_ta"], "properties": {"mo_ta": {"type": "string"}, "nguoi_dung_xin": {"type": "string"}}}),
    ("huy_buoc", ct_huy_buoc, "Bước máy của việc này nghi treo → tắt để chạy lại.", _O),
]
BANG = {t: f for t, f, _, _ in CONG_CU}
BANG.update(so_kenh_doc=ct_so_kenh_doc, so_kenh_ghi=ct_so_kenh_ghi)      # tên công cụ của 1.3.0 v11 — phiên cũ nối lại vẫn gọi được (không liệt kê)


_KHOA_RA = threading.Lock()


def _ghi(o):
    with _KHOA_RA:                                   # nhiều công cụ chạy song song → mỗi thông điệp một dòng nguyên vẹn
        sys.stdout.write(json.dumps(o, ensure_ascii=False) + "\n"); sys.stdout.flush()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    # Đo 23/11 (Windows): nạp numpy / cv2 LẦN ĐẦU trong luồng công cụ bị KẸT khi luồng chính đang chờ đọc ống dẫn stdin — kẹt tới khi có
    # dòng lệnh mới (30 phút → Claude huỷ công cụ «xem_ban_dung»). skia không bị. → nạp sẵn ở luồng chính trước vòng đọc lệnh.
    for ten in ("numpy", "cv2"):
        try:
            __import__(ten)
        except Exception as e:
            _log(f"nạp sẵn {ten} lỗi:", e)
    kenh = os.fdopen(os.dup(sys.stdin.fileno()), "r", encoding="utf-8", newline="\n")
    try:
        sys.stdin = open(os.devnull, "r", encoding="utf-8")     # thư viện nào chạm sys.stdin không giẫm kênh JSON-RPC
    except OSError:
        pass
    for dong in kenh:
        if not dong.strip():
            continue
        try:
            m = json.loads(dong)
        except ValueError:
            continue
        mid, pt = m.get("id"), m.get("method")
        if pt == "initialize":
            _ghi({"jsonrpc": "2.0", "id": mid, "result": {"protocolVersion": (m.get("params") or {}).get("protocolVersion", "2025-06-18"),
                  "capabilities": {"tools": {}}, "serverInfo": {"name": "studio", "version": "1.3.0"}}})
        elif pt == "tools/list":
            _ghi({"jsonrpc": "2.0", "id": mid, "result": {"tools": [{"name": t, "description": mo, "inputSchema": sc} for t, _, mo, sc in CONG_CU]}})
        elif pt == "tools/call":
            ten, ts = (m.get("params") or {}).get("name"), (m.get("params") or {}).get("arguments") or {}

            tok = (((m.get("params") or {}).get("_meta") or {}).get("progressToken"))
            xong = threading.Event()

            def nhip(tok=tok, xong=xong):
                """Claude Code huỷ công cụ IM LẶNG quá 30 phút (đo 23/11) — bước đọc/dựng trên máy yếu có thể lâu hơn → báo tiến độ mỗi 20 s"""
                n = 0
                while tok is not None and not xong.wait(20):
                    n += 1
                    _ghi({"jsonrpc": "2.0", "method": "notifications/progress", "params": {"progressToken": tok, "progress": n,
                                                                                         "message": f"máy vẫn đang làm ({n * 20} s)"}})
            threading.Thread(target=nhip, daemon=True).start()

            def lam(mid=mid, ten=ten, ts=ts, xong=xong):
                t0 = time.time()
                try:
                    if ten not in BANG:
                        raise LoiCongCu(f"không có công cụ {ten}")
                    noi = BANG[ten](ts)
                    _ghi({"jsonrpc": "2.0", "id": mid, "result": {"content": noi}})
                except LoiCongCu as e:
                    _ghi({"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": str(e)}], "isError": True}})
                except Exception as e:
                    _log(ten, "LỖI", traceback.format_exc())
                    _ghi({"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": f"LỖI MÁY ({type(e).__name__}: {e}) — LỖI CẦN BÁO NHÀ SẢN XUẤT nếu lặp lại"}], "isError": True}})
                finally:
                    xong.set()
                _log(ten, f"{time.time() - t0:.1f}s")
            threading.Thread(target=lam, daemon=True).start()       # công cụ dài (đọc/dựng) không chặn ping/huỷ
        elif pt == "ping":
            _ghi({"jsonrpc": "2.0", "id": mid, "result": {}})
        elif mid is not None:
            _ghi({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"không có {pt}"}})


if __name__ == "__main__":
    main()
