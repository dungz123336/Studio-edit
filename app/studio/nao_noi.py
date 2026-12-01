# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.3.0 — NỐI BỘ NÃO HỒ SƠ vào máy chủ Studio (máy ghi, máy nạp — không phụ thuộc AI có chăm hay không).

1. ghi_tin     — tin khách vào SỔ SỰ KIỆN của hồ sơ TRƯỚC khi gọi AI (AI hỏng giữa chừng thì lời khách vẫn còn).
2. dau_phien   — khối BỘ NÃO KÊNH chèn vào tin đầu của MỌI phiên AI mới.
   nhac_luot   — lượt nối lại phiên: bộ não đổi (việc khác vừa thêm điều) hoặc phiên vừa bị nén ngữ cảnh → chèn lại bản đầy đủ.
3. thu_thu     — lượt AI ngữ cảnh sạch phân loại các tin khách / dữ liệu cũ CHƯA được phân loại thành thẻ nhớ (lưới đỡ khi AI dựng quên).
4. quet_cu     — lần đầu chạy bản này: nhập mọi thứ bản cũ đã lưu (sổ kênh, góp ý, ghi nhớ, bản sắc học, MỌI đoạn chat, video đã giao)
                 vào bộ não, rồi thủ thư phân loại nền. Chạy một lần mỗi hồ sơ (đánh dấu trong bộ não), chạy lại không nhân đôi.
Không ném lỗi ra ngoài: bộ não hỏng không được làm Studio ngừng nhận tin.
"""
import glob, json, os, re, sys, threading, time, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
for _p in (HERE, os.path.join(APP, "v4", "nao"), os.path.join(APP, "v4", "du_an")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import du_lieu as D  # noqa: E402
import bo_nao as BN  # noqa: E402

DAU_MA = "Mã tin này trong bộ não kênh: "
MA_RE = re.compile(r"\bsk-\d{13}-[0-9a-f]{4}\b")
LO_CHU = 45000                 # ký tự mỗi lô thủ thư (chỉ để chia lô — không bỏ tin nào)
LO_MUC = 30
_KHOA_TT = {}
_KHOA_TT_CHUNG = threading.Lock()
DANG_CHAY = set()              # việc đang có lượt AI (server cập nhật) — thủ thư không phân loại tin của việc đang chạy


def _log(*x):
    try:
        with open(os.path.join(D.DATA, "bo-nao.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(v) for v in x) + "\n")
    except OSError:
        pass


def _an_toan(fn, mac_dinh=None):
    def boc(*a, **k):
        try:
            return fn(*a, **k)
        except Exception:
            _log(fn.__name__, "LỖI", traceback.format_exc()[-1500:])
            return mac_dinh
    boc.__name__ = fn.__name__
    return boc


# ───────────────────────────── 1. ghi tin ─────────────────────────────
@_an_toan
def ghi_tin(vid, ho_so, noi, tep=None, ma_tin=None, luc=None):
    """→ mã sự kiện (hoặc None khi không ghi được). Tin rỗng (chỉ thả tệp) vẫn ghi — «thả video không dặn gì» cũng là một sự kiện."""
    if not ho_so:
        return None
    k = f"{vid}:{ma_tin}" if ma_tin else None
    sua_nhanh = (noi or "").lstrip().startswith(("Sửa nhanh video đã giao", "Ghim góp ý"))     # 1.4.2 (V0-3): nút Bàn dựng
    sk = BN.ghi_su_kien(ho_so, "tin_khach", (noi or "").strip() or "(không ghi chữ — chỉ gửi tệp)", luc=luc, khoa_trung=k, viec=vid,
                        tep=[os.path.basename(str(x)) for x in (tep or [])][:20] or None, nguon_tin=("sua_nhanh" if sua_nhanh else None))
    return sk.get("id")


def dau_ma(sk_id):
    return f"\n\n[STUDIO] {DAU_MA}{sk_id} — phân loại bằng `bo_nao_ghi` (xu_ly) trước khi làm." if sk_id else ""


# ───────────────────────────── 2. nạp ─────────────────────────────
def _pb_da_thay(vid, pb=None):
    try:
        if pb is None:
            return int((D.doc_viec(vid) or {}).get("bo_nao_pb") or 0)
        # 1.4.2 (L07-1): nhớ thêm GIỜ đọc — lượt sau chỉ chèn phần mới sau mốc này
        D.sua_viec(vid, lambda v: (v.__setitem__("bo_nao_pb", int(pb)), v.__setitem__("bo_nao_luc", time.time()), v.pop("bo_nao_nap_lai", None)))
    except Exception:
        return 0


@_an_toan
def dau_phien(ho_so, vid):
    """khối bộ não đầy đủ cho phiên MỚI (in đủ thẻ, không cắt) + ghi «phiên bản đã thấy» vào việc"""
    if not ho_so:
        return ""
    quet_cu(ho_so)                                   # hồ sơ chưa nhập dữ liệu bản cũ → nhập ngay (phần máy, vài giây)
    k = BN.khoi_nap(ho_so, vid)
    _pb_da_thay(vid, BN.phien_ban(ho_so))
    return k


@_an_toan
def nhac_luot(ho_so, vid, chu):
    """lượt NỐI LẠI phiên: → phần chèn trước lời của lượt (có thể rỗng)"""
    if not ho_so:
        return ""
    v = D.doc_viec(vid) or {}
    pb = BN.phien_ban(ho_so)
    if v.get("bo_nao_nap_lai"):
        k = ("[STUDIO] Phiên này vừa được NÉN ngữ cảnh — đọc lại BỘ NÃO KÊNH đầy đủ dưới đây (thay cho mọi bản cũ bạn nhớ):\n"
             + BN.khoi_nap(ho_so, vid))
    elif pb > int(v.get("bo_nao_pb") or 0):
        k = BN.khoi_cap_nhat(ho_so, int(v.get("bo_nao_pb") or 0), vid,
                             tu_luc=float(v["bo_nao_luc"]) if v.get("bo_nao_luc") else None)   # 1.4.2 (L07-1): chỉ phần mới
        if not k:
            _pb_da_thay(vid, pb)
            return ""
    elif DAU_MA in (chu or ""):
        k = ("[STUDIO] Nhắc: bộ não kênh không đổi kể từ lần bạn đọc (phiên bản " + str(pb) + "). Đọc lại bằng `bo_nao_doc` nếu không còn nhớ rõ. "
             "Tin mới của khách bên dưới: phân loại bằng `bo_nao_ghi`, rồi CẬP NHẬT PHIẾU YÊU CẦU (`yeu_cau_ghi`) trước khi sửa.")
    else:
        return ""
    _pb_da_thay(vid, pb)
    return k + "\n---\n"


@_an_toan
def da_nen(vid):
    """phiên của việc vừa bị nén ngữ cảnh (Claude Code tự nén) → lượt sau chèn lại bộ não đầy đủ"""
    D.sua_viec(vid, lambda v: v.__setitem__("bo_nao_nap_lai", time.time()))   # 1.4.2 (L07-7): mốc giờ nén — MCP chèn lại ngay trong lượt


# ───────────────────────────── 3. thủ thư ─────────────────────────────
LOI_THU_THU = """Bạn là THỦ THƯ bộ não của một kênh video. Bạn KHÔNG dựng video. Việc của bạn: đọc từng mục dưới đây (tin khách nhắn cho phần mềm dựng
video, hoặc dữ liệu bản cũ của phần mềm đã lưu về kênh) và phân loại để phần mềm NHỚ đúng điều khách muốn cho mọi video về sau.

QUY TẮC:
- Mỗi mục một kết quả, kq là một trong:
  · "the": mục có lời dặn / lời chê / mong muốn về CÁCH LÀM video (cắt, nhịp, chữ, phụ đề, màu, B-roll, hiệu ứng, âm thanh, bìa, cách viết
    tên riêng, cách làm việc…) → viết thẻ. Mặc định phạm vi CẢ KÊNH; chỉ để phạm vi `video` / `loai_video` khi lời khách nói rõ vậy.
    Một mục có nhiều ý → nhiều thẻ, mỗi thẻ một ý.
  · "da_co": ý đó đã có thẻ còn hiệu lực đúng nghĩa (ghi mã thẻ vào `the_co`).
  · "chi_video": chỉ thuộc NỘI DUNG một video (đổi một chữ, một con số, chọn cảnh cụ thể, sửa lỗi chính tả một câu).
  · "khong_gop_y": giao việc không kèm ý nào về cách làm, câu hỏi, chào hỏi, báo lỗi máy.
- Thẻ: {"dieu": viết đủ ý để người khác đọc hiểu và làm theo được, "nguyen_van": TRÍCH ĐÚNG đoạn lời gốc (không diễn giải),
  "chu_de": cat|nhip|chu|phu_de|mau|broll|chuyen_canh|hieu_ung|am|bia|bo_cuc|tu_rieng|quy_trinh|khac,
  "pham_vi": {"kieu": "kenh"} hoặc {"kieu": "video"|"loai_video", "gia_tri": "..."},
  "loai": "gu" (sở thích, cách làm khách muốn) | "loi_da_gap" (khách chê vì phần mềm làm SAI: cắt mất chữ, bịa số, sai chính tả…),
  "nguon": xem dưới, "thay": [mã thẻ cũ mà điều mới này THAY THẾ / nói ngược lại]}.
- Nguồn của thẻ: mục loại TIN KHÁCH → "khach_noi". Mục DỮ LIỆU CŨ → "du_lieu_cu" nếu đó là điều khách đã dặn / đã chọn; "video_mau" nếu
  học từ video mẫu khách đưa; "ai_quan_sat" nếu đó là điều AI tự nhận xét / tự suy ra (ghi «nguồn: ai», bản sắc tự gom…). Điều AI tự suy ra
  KHÔNG bao giờ được viết thành lệnh cấm. Không suy «khách không thích X» chỉ vì video cũ chưa dùng X.
- Tin khách mới hơn thắng tin cũ hơn: điều mới nói ngược điều cũ → thẻ mới với "thay": [mã thẻ cũ].
- Tin cho thấy khách CHƯA ƯNG một video → "chua_ung": true.
- Tên riêng / thuật ngữ khách viết đúng (CapCut, Claude, UltraViewer…) và cách máy từng nghe nhầm → `tu_rieng`.
- Không bỏ sót mục nào, không thêm điều khách không nói.

CHỈ trả JSON đúng khuôn:
{"ket_qua": [{"su_kien": "sk-…", "kq": "the|da_co|chi_video|khong_gop_y", "the": [ {thẻ}, … ], "the_co": "t0003", "chua_ung": false,
  "ly_do": "một câu"}], "tu_rieng": [{"tu": "CapCut", "nghe_nham": ["Cắp cắt"]}]}

THẺ ĐANG CÓ CỦA KÊNH (mã trong ngoặc vuông):
{the_dang_co}

CÁC MỤC CẦN PHÂN LOẠI (cũ trước):
{muc}
"""


def _kiem_tt(ids):
    def k(o):
        if not isinstance(o, dict) or not isinstance(o.get("ket_qua"), list):
            return "cần object có `ket_qua` là danh sách"
        thay = {str(x.get("su_kien")) for x in o["ket_qua"] if isinstance(x, dict)}
        thieu = [i for i in ids if i not in thay]
        if thieu:
            return f"thiếu kết quả cho {len(thieu)} mục: {thieu[:10]}"
        for x in o["ket_qua"]:
            if not isinstance(x, dict) or x.get("kq") not in ("the", "da_co", "chi_video", "khong_gop_y"):
                return f"mục {x.get('su_kien') if isinstance(x, dict) else x}: `kq` sai"
            if x["kq"] == "the" and not (isinstance(x.get("the"), list) and x["the"] and all(isinstance(t, dict) and t.get("dieu") for t in x["the"])):
                return f"mục {x['su_kien']}: kq=the cần `the` là danh sách thẻ có `dieu`"
        return None
    return k


def _the_dang_co(hs):
    ds = BN.doc_the(hs)
    return "\n".join(f"[{t['id']}] ({t.get('chu_de')}, {BN.NGUON_TEN.get(t.get('nguon'))}) {t['dieu']}" for t in ds) or "(chưa có thẻ nào)"


def _dong_muc(sk):
    loai = "TIN KHÁCH" if sk.get("loai") == "tin_khach" else "DỮ LIỆU CŨ"
    dau = f"[{sk['id']}] {loai} · {sk.get('ngay')}" + (f" · tệp {sk['ten_tep']}" if sk.get("ten_tep") else "") \
        + (f" · việc «{sk['ten_viec']}»" if sk.get("ten_viec") else "") \
        + (" · TỪ NÚT SỬA NHANH: mặc định `chi_video` (chỉ video này) — chỉ viết thẻ kênh khi chính lời khách nói rõ «cả kênh / từ giờ / "
           "các video sau»; không suy từ một cú bấm" if sk.get("nguon_tin") == "sua_nhanh" else "")
    return f"{dau}\n{sk.get('noi_dung')}\n"


def _ap(hs, o, theo_id):
    """áp kết quả thủ thư → thẻ + phân loại. Thẻ sai khuôn: bỏ thẻ đó, mục vẫn được giữ CHỜ (lượt sau phân loại lại)"""
    n_the = n_xl = 0
    for x in o.get("ket_qua") or []:
        sk = theo_id.get(str(x.get("su_kien")))
        if not sk:
            continue
        kq, ma, hong = x["kq"], [], False
        if kq == "the":
            for t in x.get("the") or []:
                t = dict(t)
                if sk["loai"] == "tin_khach":
                    t["nguon"] = "khach_noi"
                    t["nguyen_van"] = (t.get("nguyen_van") or "").strip() or sk.get("noi_dung")
                elif t.get("nguon") not in ("du_lieu_cu", "video_mau", "ai_quan_sat"):
                    t["nguon"] = "du_lieu_cu"
                t["su_kien"] = [sk["id"]]
                t["video"] = sk.get("viec") or ""
                t["ngay"] = str(sk.get("ngay") or "")[:10]       # ngày KHÁCH NÓI, không phải ngày phân loại
                try:
                    ma.append(BN.ghi_the(hs, t, thay=[m for m in (t.get("thay") or []) if m], boi="thu_thu")["id"])
                except BN.LoiBoNao as e:
                    if t.get("thay"):                     # thay sai mã / nguồn yếu không thay được → vẫn ghi thẻ, không thay
                        try:
                            ma.append(BN.ghi_the(hs, dict(t, thay=None), boi="thu_thu")["id"])
                            continue
                        except BN.LoiBoNao:
                            pass
                    _log(hs, sk["id"], "thẻ sai khuôn:", e)
                    hong = True
            n_the += len(ma)
        elif kq == "da_co" and x.get("the_co"):
            BN.xac_nhan_lai(hs, str(x["the_co"]))
            ma = [str(x["the_co"])]
        if hong and not ma:
            continue
        if BN.danh_dau_xu_ly(hs, sk["id"], kq, the=",".join(ma) or None, ly_do=(x.get("ly_do") or "") + " (thủ thư)"):
            n_xl += 1
        if x.get("chua_ung") and sk.get("viec"):
            for vd in _video_cua_viec(sk["viec"]):
                try:
                    if BN.doc_the_video(hs, vd):
                        BN.ghi_the_video(hs, vd, chua_ung=True, them_gop_y={"su_kien": sk["id"], "ngay": sk.get("ngay"), "noi_dung": sk.get("noi_dung")})
                except BN.LoiBoNao:
                    pass
    for x in o.get("tu_rieng") or []:
        if isinstance(x, dict) and x.get("tu"):
            try:
                BN.ghi_tu_rieng(hs, x["tu"], x.get("nghe_nham") if isinstance(x.get("nghe_nham"), list) else None)
            except BN.LoiBoNao:
                pass
    return n_the, n_xl


def _video_cua_viec(vid):
    try:
        v = D.doc_viec(vid) or {}
    except Exception:
        return []
    return [os.path.basename(str(x if isinstance(x, str) else (x or {}).get("duong") or "").rstrip("\\/")) for x in v.get("du_an") or [] if x]


def _khoa_hs(hs):
    with _KHOA_TT_CHUNG:
        return _KHOA_TT.setdefault(hs, threading.Lock())


def thu_thu(hs, chi_viec=None, toi_da_lo=200):
    """phân loại các mục CHỜ của hồ sơ (bỏ qua tin của việc đang có lượt AI — AI của việc đó tự phân loại). Một hồ sơ chỉ một thủ thư một lúc.
    → {"lo", "the", "xu_ly", "loi"}"""
    kq = {"lo": 0, "the": 0, "xu_ly": 0, "loi": None}
    k = _khoa_hs(hs)
    if not k.acquire(blocking=False):
        kq["loi"] = "thủ thư khác đang chạy"
        return kq
    try:
        import luot_phu
        cd = D.cai_dat()
        mdl = cd.get("model_phu") if cd.get("model_phu") not in (None, "", "giong_chinh") else cd.get("model")
        bo_qua = set()
        for _ in range(toi_da_lo):
            cho = [s for s in BN.cho_xu_ly(hs) if s["id"] not in bo_qua and (s.get("viec") not in DANG_CHAY or s.get("viec") == chi_viec)
                   and (chi_viec is None or s.get("viec") in (chi_viec, None) or s.get("loai") == "du_lieu_cu")]
            if not cho:
                break
            lo, dai = [], 0
            for s in cho:
                d = len(_dong_muc(s))
                if lo and (dai + d > LO_CHU or len(lo) >= LO_MUC):
                    break
                lo.append(s)
                dai += d
            theo_id = {s["id"]: s for s in lo}
            loi = LOI_THU_THU.replace("{the_dang_co}", _the_dang_co(hs)).replace("{muc}", "\n".join(_dong_muc(s) for s in lo))
            o, r = luot_phu.goi_json(loi, kiem=_kiem_tt(list(theo_id)), vid=chi_viec, nhan="thu_thu", model=mdl, ho_so=hs)
            kq["lo"] += 1
            if o is None:
                kq["loi"] = r.get("loai_loi") or r.get("loi") or "không rõ"
                _log(hs, "thủ thư dừng:", kq["loi"], str(r.get("loi"))[:300])
                if r.get("loai_loi") == "sai_khuon":
                    bo_qua.update(theo_id)                  # lô này để lần sau, lô khác vẫn chạy
                    continue
                break
            a, b = _ap(hs, o, theo_id)
            kq["the"] += a
            kq["xu_ly"] += b
            bo_qua.update(i for i in theo_id if i in {s["id"] for s in BN.cho_xu_ly(hs)})
        _log(hs, "thủ thư:", json.dumps(kq, ensure_ascii=False))
        try:
            gom(hs, model=mdl)
        except Exception:
            _log(hs, "gom não LỖI", traceback.format_exc()[-800:])
        return kq
    except Exception as e:
        _log(hs, "thủ thư LỖI", traceback.format_exc()[-1500:])
        kq["loi"] = f"{type(e).__name__}: {e}"
        return kq
    finally:
        k.release()


LOI_GOM = """Bạn là THỦ THƯ bộ não của một kênh video. Dưới đây là mọi điều kênh đang ghi nhớ (thẻ còn hiệu lực). Tìm các nhóm thẻ TRÙNG Ý
(cùng một điều, nói khác chữ hoặc lặp lại) và gộp mỗi nhóm thành MỘT thẻ. KHÔNG gộp hai điều khác nhau, KHÔNG đổi nghĩa, KHÔNG bỏ chi tiết nào
của các thẻ trong nhóm (con số, phạm vi, ngoại lệ). Hai thẻ nói NGƯỢC nhau thì không gộp — ghi vào `mau_thuan`.

THẺ:
{the}

CHỈ trả JSON: {{"gop": [{{"the": ["t0003", "t0017"], "dieu": "điều đã gộp, đủ ý", "chu_de": "…"}}], "mau_thuan": [["t0005", "t0040"]]}}
"""


def gom(hs, model=None, toi_thieu_moi=8):
    """GOM NÃO định kỳ (A5): khi có ≥ toi_thieu_moi thẻ mới kể từ lần gom trước → AI gộp thẻ trùng ý. Máy kiểm: nhóm ≥ 2 thẻ còn hiệu lực,
    cùng phạm vi; thẻ gộp lấy nguồn MẠNH nhất, giữ đủ nguyên văn các thẻ cũ, các thẻ cũ chuyển «đã thay» (vẫn tra lại được). → số nhóm đã gộp"""
    ds = BN.doc_the(hs)
    tt = BN.trang_thai(hs)
    if len(ds) < 2 or len(ds) - int(tt.get("so_the_luc_gom") or 0) < toi_thieu_moi:
        return 0
    import luot_phu
    the = "\n".join(f"[{t['id']}] ({t.get('chu_de')}; {BN._dong_pham_vi(t.get('pham_vi'))}; {BN.NGUON_TEN.get(t.get('nguon'))}) {t['dieu']}" for t in ds)
    co = {t["id"]: t for t in ds}

    def kiem(o):
        if not isinstance(o, dict) or not isinstance(o.get("gop"), list):
            return "cần {gop: [...]}"
        for g in o["gop"]:
            if not isinstance(g, dict) or not isinstance(g.get("the"), list) or len(g["the"]) < 2 or not str(g.get("dieu") or "").strip():
                return "mỗi nhóm cần `the` (≥ 2 mã) và `dieu`"
            if any(m not in co for m in g["the"]):
                return f"mã thẻ không có / không còn hiệu lực trong nhóm {g['the']}"
        return None
    o, r = luot_phu.goi_json(LOI_GOM.replace("{the}", the), kiem=kiem, nhan="gom_nao", model=model, ho_so=hs)
    if o is None:
        return 0
    n = 0
    for g in o["gop"]:
        nhom = [co[m] for m in dict.fromkeys(g["the"]) if m in co and co[m].get("trang_thai") == "hieu_luc"]
        if len(nhom) < 2 or len({json.dumps(t.get("pham_vi"), sort_keys=True) for t in nhom}) > 1:
            continue
        manh = min(nhom, key=lambda t: BN.NGUON.index(t.get("nguon") or "ai_quan_sat"))
        nv = " / ".join(dict.fromkeys((t.get("nguyen_van") or "").strip() for t in nhom if (t.get("nguyen_van") or "").strip()))
        try:
            moi = BN.ghi_the(hs, {"dieu": g["dieu"], "nguyen_van": nv or g["dieu"], "chu_de": g.get("chu_de") or manh.get("chu_de"),
                                  "pham_vi": manh.get("pham_vi"), "nguon": manh.get("nguon"), "loai": manh.get("loai") or "gu",
                                  "su_kien": [x for t in nhom for x in (t.get("su_kien") or [])],
                                  "ngay": max(str(t.get("ngay") or "") for t in nhom)}, thay=[t["id"] for t in nhom], boi="ai")   # 1.4.2 (L07-16)
        except BN.LoiBoNao as e:
            _log(hs, "gom: bỏ nhóm", g["the"], e)
            continue
        for t in nhom:
            co.pop(t["id"], None)
        co[moi["id"]] = moi
        n += 1
    with BN.khoa(hs):
        tt = BN.trang_thai(hs)
        tt["so_the_luc_gom"] = len(BN.doc_the(hs))
        tt["gom_luc"] = time.time()
        BN._luu_tt(hs, tt)
    _log(hs, f"gom não: gộp {n} nhóm; mâu thuẫn: {o.get('mau_thuan')}")
    return n


def _duoc_goi_ai():
    """chỉ chạy lượt AI nền khi bản quyền hợp lệ + Claude Code có trên máy (giống cổng gửi tin)"""
    try:
        import ban_quyen
        ok, _, _ = ban_quyen.gac()
        if not ok:
            return False
    except Exception:
        return False
    try:
        import bac_si
        return bool(bac_si.tim_claude())
    except Exception:
        return False


def thu_thu_nen(hs, chi_viec=None):
    if not hs or not D.cai_dat().get("bo_nao_thu_thu", True):
        return

    def chay():
        if _duoc_goi_ai():
            thu_thu(hs, chi_viec)
    threading.Thread(target=chay, daemon=True, name=f"thu-thu-{hs}").start()


@_an_toan
def sau_luot(hs, vid):
    """lượt AI của việc vừa xong: còn tin của việc này chưa phân loại → thủ thư nền"""
    if hs and any(s.get("viec") == vid for s in BN.cho_xu_ly(hs)):
        thu_thu_nen(hs, vid)


# ───────────────────────────── 4. quét dữ liệu bản cũ ─────────────────────────────
TEP_CU = ("phong-cach.md", "gop-y.md", "HOI.md", "anh-bia.md", "style-spec.json")
DAU_BAN_MAY = "# Bộ não kênh — bản hiện hành"


def la_tep_mau(ten, noi_dung):
    """1.4.2 (V7-1): nội dung tệp hồ sơ còn y nguyên tệp mẫu nao/ca-nhan/_mau/<ten> (khách chưa điền gì) → True"""
    mau = _doc(os.path.join(D.SKILL, "nao", "ca-nhan", "_mau", ten)).strip()
    if not mau:
        return False
    chuan = lambda s: re.sub(r"\s+", " ", s or "").strip()          # noqa: E731
    return chuan(noi_dung) == chuan(mau) or chuan(noi_dung).startswith(chuan(mau)[:200]) and len(noi_dung) <= len(mau) + 40


@_an_toan
def don_nhiem(hs):
    """1.4.2 (V7-1): hồ sơ đã bị nhiễm ở bản ≤ 1.4.1 — tin chờ phân loại đến từ việc Đạo diễn hoặc là tệp mẫu → máy đánh dấu đã xử lý
    (khong_gop_y, lý do ghi rõ). Sổ sự kiện giữ nguyên (không xoá dòng nào). → số mục đã dọn"""
    n = 0
    for sk in BN.cho_xu_ly(hs):
        ly = None
        if sk.get("viec"):
            try:
                if (D.doc_viec(sk["viec"]) or {}).get("loai") == "dao_dien":
                    ly = "tin của việc Đạo diễn kênh — không phải lời dặn cách dựng (1.4.2 dọn nhiễm)"
            except Exception:
                pass
        if not ly and sk.get("loai") == "du_lieu_cu" and sk.get("ten_tep") in TEP_CU and la_tep_mau(sk["ten_tep"], sk.get("noi_dung") or ""):
            ly = "tệp mẫu chưa điền của hồ sơ — không phải lời khách (1.4.2 dọn nhiễm)"
        if ly:
            try:
                BN.danh_dau_xu_ly(hs, sk["id"], "khong_gop_y", ly_do=ly)
                n += 1
            except Exception:
                pass
    return n


def _doc(p):
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def _muc_ban_sac_cu(t):
    """BAN-SAC.md của 1.3.0 v11 (AI nối đuôi tự do): mỗi «## <ngày> · nguồn: <x>» là một mục riêng (giữ nhãn nguồn để thủ thư phân biệt)"""
    ra = []
    for m in re.finditer(r"^##\s+(.+?)\n(.*?)(?=^##\s|\Z)", t, re.S | re.M):
        nd = m.group(2).strip()
        if nd:
            ra.append((m.group(1).strip(), nd))
    return ra or ([("toàn tệp", t.strip())] if t.strip() else [])


def _thu_muc_du_an():
    try:
        import don_rac
        return don_rac.thu_muc_du_an()
    except Exception:
        return None


def _ghi_video_cu(hs, d, vid=None):
    """thẻ video cho một dự án ĐÃ GIAO của bản cũ — số liệu đếm từ du-an.json nếu có; dự án 1.2.x chỉ có đường dẫn + ngày"""
    tp = os.path.join(d, "dung", "thanh-pham.mp4")
    if not os.path.isfile(tp):
        return False
    ma = os.path.basename(d.rstrip("\\/"))
    if BN.doc_the_video(hs, ma):
        return False
    dl = {"du_an": os.path.abspath(d), "viec": vid, "luc_giao": os.path.getmtime(tp), "tu_ban_cu": True}
    try:
        import du_an as DA, yeu_cau as YC
        if os.path.isfile(os.path.join(d, "du-an.json")):
            st = YC.su_that(DA.doc(d))
            dl.update(dai=st.get("dai_giay"), da_dung=st)
            dl["nguon"] = [str(n.get("duong") if isinstance(n, dict) else n) for n in DA.doc(d).get("nguon") or [] if n]
    except Exception:
        pass
    if "nguon" not in dl:
        ph = D.doc_json(os.path.join(d, "phieu.json"), {}) or {}
        dl["nguon"] = [str(x) for x in (ph.get("video") or ph.get("nguon") or []) if isinstance(x, str)][:10]
    BN.ghi_the_video(hs, ma, **dl)
    return True


def quet_cu(hs, ep=False):
    """nhập dữ liệu bản cũ của MỘT hồ sơ vào bộ não (phần máy — không gọi AI). Đánh dấu đã làm trong trang-thai.json."""
    try:
        if not ep and BN.trang_thai(hs).get("da_chuyen", {}).get("v1"):
            return None
    except BN.LoiBoNao:
        return None
    t0 = time.time()
    dem = {"tep": 0, "tin": 0, "video": 0}
    thu = BN.thu_muc_ho_so(hs)
    try:
        with BN.khoa(hs, toi_da=120):
            for ten in TEP_CU:
                t = _doc(os.path.join(thu, ten)).strip()
                if t and la_tep_mau(ten, t):                 # 1.4.2 (V7-1): tệp MẪU chưa ai điền (HOI.md, gop-y.md…) không phải lời khách
                    continue
                if t:
                    BN.ghi_su_kien(hs, "du_lieu_cu", t, luc=os.path.getmtime(os.path.join(thu, ten)), khoa_trung=f"cu:{ten}:{len(t)}", ten_tep=ten)
                    dem["tep"] += 1
            gn = os.path.join(thu, "ghi-nho-ai")
            for p in sorted(glob.glob(os.path.join(gn, "*.md"))):
                t = _doc(p).strip()
                if t:
                    BN.ghi_su_kien(hs, "du_lieu_cu", t, luc=os.path.getmtime(p), khoa_trung=f"cu:ghi-nho-ai/{os.path.basename(p)}:{len(t)}",
                                   ten_tep="ghi-nho-ai/" + os.path.basename(p) + " (ghi nhớ do AI bản cũ tự viết)")
                    dem["tep"] += 1
            bs = os.path.join(thu, "BAN-SAC.md")
            t = _doc(bs)
            if t.strip() and not t.lstrip().startswith(DAU_BAN_MAY):
                for i, (dau, nd) in enumerate(_muc_ban_sac_cu(t)):
                    BN.ghi_su_kien(hs, "du_lieu_cu", nd, luc=os.path.getmtime(bs) - 1 + i * 1e-3, khoa_trung=f"cu:BAN-SAC:{i}:{len(nd)}",
                                   ten_tep=f"sổ kênh cũ — {dau}")
                    dem["tep"] += 1
                try:
                    os.replace(bs, os.path.join(thu, "BAN-SAC.cu.md"))     # giữ bản cũ; BAN-SAC.md từ nay do máy dựng
                except OSError:
                    pass
            for v in sorted(D.ds_viec(hs), key=lambda x: x.get("tao_luc") or 0):
                try:
                    vv = D.doc_viec(v["id"])
                except Exception:
                    continue
                if (vv.get("loai") or v.get("loai")) == "dao_dien":    # 1.4.2 (V7-1): tin Đạo diễn (7 câu nạp nhanh, số liệu, kịch bản)
                    continue                                          # là bộ não ĐẠO DIỄN, không phải lời dặn cách DỰNG
                for tin in vv.get("tin") or []:
                    if not isinstance(tin, dict) or tin.get("vai") != "nguoi_dung":
                        continue
                    nd = str(tin.get("noi_dung") or "").strip()
                    if not nd and not tin.get("tep"):
                        continue
                    k = f"{v['id']}:{tin.get('ma_tin')}" if tin.get("ma_tin") else f"{v['id']}:{tin.get('luc')}"
                    sk = BN.ghi_su_kien(hs, "tin_khach", nd or "(không ghi chữ — chỉ gửi tệp)", luc=tin.get("luc"), khoa_trung=k,
                                        viec=v["id"], ten_viec=vv.get("ten"), tep=tin.get("tep") or None, tu_ban_cu=True)
                    dem["tin"] += 0 if sk.get("trung") else 1
        goc = _thu_muc_du_an()
        da = set()
        for v in D.ds_viec(hs):
            for x in _video_cua_viec(v["id"]):
                da.add(x)
                if goc and _ghi_video_cu(hs, os.path.join(goc, x), v["id"]):
                    dem["video"] += 1
        if goc and os.path.isdir(goc):
            for x in os.listdir(goc):
                d = os.path.join(goc, x)
                if x in da or not os.path.isfile(os.path.join(d, "phieu.json")):
                    continue
                if (D.doc_json(os.path.join(d, "phieu.json"), {}) or {}).get("ho_so") == hs and _ghi_video_cu(hs, d):
                    dem["video"] += 1
        with BN.khoa(hs):
            tt = BN.trang_thai(hs)
            tt.setdefault("da_chuyen", {})["v1"] = {"luc": time.time(), **dem}
            BN._luu_tt(hs, tt)
        BN.dung_ban_hien_hanh(hs)
        _log(hs, f"quét dữ liệu bản cũ xong {time.time() - t0:.1f} s:", json.dumps(dem, ensure_ascii=False))
        return dem
    except Exception:
        _log(hs, "quét dữ liệu cũ LỖI", traceback.format_exc()[-1500:])
        return None


def khoi_dong_nen():
    """gọi một lần khi Studio bật: mọi hồ sơ chưa nhập dữ liệu cũ → nhập (máy), rồi thủ thư phân loại nền (AI, ngữ cảnh sạch) lần lượt."""
    def chay():
        time.sleep(20)                                  # để Studio mở giao diện, khôi phục việc dở trước
        for h in D.ds_ho_so():
            hs = h.get("ten")
            if not hs:
                continue
            quet_cu(hs)
        if not D.cai_dat().get("bo_nao_thu_thu", True) or not _duoc_goi_ai():
            return
        for h in D.ds_ho_so():
            hs = h.get("ten")
            try:
                if hs and BN.cho_xu_ly(hs):
                    thu_thu(hs)
            except Exception:
                _log(hs, "thủ thư nền LỖI", traceback.format_exc()[-800:])
    threading.Thread(target=chay, daemon=True, name="bo-nao-khoi-dong").start()
