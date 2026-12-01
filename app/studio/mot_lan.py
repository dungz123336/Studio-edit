# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.2.24 — LUỒNG MỘT LẦN: ĐỌC (máy) → TƯ DUY (AI, một lượt) → DỰNG (máy) → NHÌN LẠI (AI, một lượt) → GIAO (máy).

Đo 17/11 trên 4 video thật của lô đêm: AI nhiều lượt (cách cũ) 34–90 lượt, 4,2–16,1 triệu token/video, phần lớn là AI tự gọi lại
`st.py` để CHỜ bước máy nặng (mỗi lần chờ ~9 phút gửi lại cả ngữ cảnh). Luồng một lần: máy tự chạy và tự chờ các bước máy
(không tốn token lúc chờ), AI chỉ được gọi để QUYẾT: 0,65–1,32 triệu token/video, không lần nào treo.

Không bỏ tính năng nào:
- Chỉ áp cho việc MỚI có đúng MỘT video người nói và không kèm gì khác (ảnh, âm thanh, giọng, LUT, font, kịch bản, video mẫu, thư mục,
  kiểu chữ/tài nguyên ghim, phong cách nhanh, Giọng nói AI) — đúng dạng của mỗi việc trong một LÔ video. Mọi việc khác đi đường cũ.
- Hỏng ở bất kỳ đâu (máy báo lỗi lạ, AI lỗi / hết lượt / mạng, máy chặn quá 2 lần) → giao lại cho ĐƯỜNG CŨ (AI nhiều lượt, đủ công cụ)
  làm tiếp từ chỗ đang dở, cùng phiên Claude — không làm lại phần đã xong.
- Nhìn lại thành phẩm (xem-lai.jpg, bìa, phiếu tự soi, bản đồ nghe) như bước 6 của đường cũ; AI sửa được công thức rồi máy dựng lại.
- Cài đặt `che_do_ai`: "mot_lan" (mặc định) | "nhieu_luot" (luôn đường cũ).
"""
import os, re, subprocess, threading, time

import du_lieu as D

CHO_TOI_DA = 3000            # mỗi lần gọi st.py chờ tối đa 50 phút (máy tự gọi lại khi rc 75 — không tốn token)
SUA_TOI_DA = 5               # máy chặn → AI sửa (phiên riêng) tối đa 5 lần, rồi mới giao đường cũ. Đo lô 4 video 18/11: một lượt sửa
                             # phiên riêng 0,07–0,28 triệu token; rơi về đường cũ 0,9–4,5 triệu (resume phiên chính ~150–180 nghìn mỗi lần gọi)
NHIN_TOI_DA = 2              # AI nhìn lại → sửa → dựng lại tối đa 2 lần
CONG_CU_MOT_LAN = "Read,Write,Edit,Glob,Grep,Bash"   # Bash CHỈ được chạy lệnh soi (cho_phep) — lệnh khác bị từ chối
LENH_SOI = ("v2/st.py nhanh khung", "v2/st.py nhanh mau", "v2/st.py nhanh mat-na", "scripts/kieu_chu.py")


def cho_phep():
    """1.2.24 (A1): quyền của lượt luồng một lần: đọc/ghi + Bash chỉ cho các lệnh SOI (như đường cũ, AI soi được khung ở giây bất kỳ).
    Lệnh khác (tron, giao, xoá…) không khớp → Claude Code chạy -p từ chối, máy vẫn là bên dựng/giao."""
    py = D.py_skill()
    return ["Read", "Write", "Edit", "Glob", "Grep"] + [f'Bash("{py}" {l}:*)' for l in LENH_SOI]
DUOI_VIDEO = (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".mts", ".m2ts", ".3gp", ".mxf")
DAU_PHAN_KHAC = ("VIDEO MẪU", "ẢNH người dùng gửi kèm", "ÂM THANH người dùng gửi kèm", "LUT MÀU người dùng gửi", "FONT người dùng gửi",
                 "FILE KỊCH BẢN", "THƯ MỤC người dùng KẾT NỐI", "File GIỌNG NÓI", "Giọng nói AI", "Tài nguyên người dùng tự chọn",
                 "PHONG CÁCH NHANH", "KHÔNG ghi yêu cầu", "TIẾP NỐI")
# 1.2.25: chỉ bắt khi tin NHẮC TỚI video/bản trước hoặc dùng tệp mới làm cảnh chèn cho việc cũ. Bản đầu bắt cả chữ "broll", "chèn",
# "sửa" đứng riêng → câu yêu cầu chuẩn «thêm broll động, broll trong suốt…» bị coi là việc cũ, video mới sau khi làm mới phiên không đi
# luồng một lần (E2E 21/11: video 2 tốn 2,47 triệu thay vì ~1,3).
_CU = r"(?:trước|cũ|vừa (?:rồi|xong|làm|dựng|gửi)|vừa nãy|lúc nãy|hôm qua|hôm trước|kia|đó|ấy|ban nãy|phía trên)"
LIEN_QUAN_CU = re.compile(
    r"(?:video|bản|clip|dự án|phần|tập) " + _CU + r"|"                                   # «video trước», «bản cũ», «dự án hôm qua»
    r"(?:làm|dùng làm|để làm|là|thành) (?:cảnh chèn|b-?roll)|"                              # tệp mới là b-roll / cảnh chèn
    r"(?:chèn|ghép|nối|thêm|gắn|đưa|thay) (?:nó |đoạn này |clip này |video này |cái này )?(?:vào|với|cho|sau|trước) "
    r"(?:video|bản|clip|dự án|phần|tập)(?! này)|"                                            # «ghép vào video …» (không phải «video này»)
    r"thay (?:cảnh|đoạn|clip) (?:trong|ở|của)|sửa lại (?:video|bản|clip)|làm lại (?:video|bản|clip) (?!này)", re.I)
GIONG = re.compile(r"giọng|lồng tiếng|voice|thuyết minh|đọc lời|clone|nhân bản", re.I)
KHOI_VIDEO = re.compile(r"File video người dùng vừa thả vào Studio \(đã nằm trên máy\):\n((?:- .+\n?)+)")
GIAO_RE = re.compile(r"\[GIAO(?:\s+bia\s*=\s*(\d+))?\]", re.I)
SUA_RE = re.compile(r"\[SỬA\]", re.I)
# 1.2.24: máy chặn in "<BƯỚC>: DỪNG" — bước "tron" in "TRỌN: DỪNG" (luật) HOẶC "TRON: DỪNG — THIẾU TRƯỜNG" (buoc.upper(), không dấu)
# → bắt cả hai; trước chỉ bắt "TRỌN" nên thiếu trường bị coi là lỗi máy và giao đường cũ (đo 18/11: việc 0095 lô 4)
DUNG_RE = re.compile(r"TR[ỌO]N: DỪNG")
TRA_LOI_RE = re.compile(r"\[TRẢ LỜI(?:\s+bia\s*=\s*(\d+))?\]", re.I)
TIEN_DO = re.compile(r"^\s+\d\d:\d\d:\d\d |^▶ ")
# 1.2.24 (C13): ổ đầy — AI không sửa được; giao cho đường cũ chỉ tốn token → báo thẳng người dùng, chờ họ dọn rồi nhắn «tiếp tục»
O_DAY_RE = re.compile(r"ổ chứa dự án[^\n]{0,16}chỉ còn|No space left|Errno 28|ENOSPC|not enough space on the disk|WinError 112|thiếu chỗ trống", re.I)


def _bao_o_day(dc, vid, ra):
    dong = next((l.strip() for l in (ra or "").splitlines() if O_DAY_RE.search(l)), "")
    dc._tin(vid, "claude", "Ổ đĩa chứa dự án không còn đủ chỗ trống để làm tiếp"
            + (f" (máy báo: {dong[:300]})" if dong else "")
            + ". Bạn mở Hệ thống → Dọn rác (hoặc xoá bớt tệp trên ổ đó) rồi nhắn «tiếp tục» — phần máy đã đọc và công thức vẫn giữ nguyên, "
              "không phải làm lại từ đầu.")
    return ("xong", None)


def bat():
    try:
        return (D.cai_dat() or {}).get("che_do_ai", "mot_lan") != "nhieu_luot"
    except Exception:
        return True


def du_dieu_kien(v, chu):
    """→ {"video", "yeu_cau"} khi việc đi được luồng một lần; không → None (đi đường cũ)"""
    # 1.2.25: chat cũ vừa được làm mới phiên (phien.py: video mới / phiên quá dài) → tin mới là MỘT video mới thì cũng đi luồng một lần
    # (khách HC: luồng một lần 0 lần chạy vì mọi chat đều đã có phiên). Tin nói tới video/dự án cũ (chèn, ghép, thêm vào…) → đường cũ.
    moi_xoay = bool(v.get("ban_giao")) and not v.get("phien")
    if not bat() or v.get("phien") or (v.get("luot") and not moi_xoay) or (v.get("loai") not in (None, "dung")):
        return None
    tin_nd = [t for t in (v.get("tin") or []) if t.get("vai") == "nguoi_dung"]
    if moi_xoay:
        tin_nd = tin_nd[-1:]
        if tin_nd and LIEN_QUAN_CU.search(tin_nd[0].get("noi_dung") or ""):
            return None
    if len(tin_nd) != 1:
        return None
    t0 = tin_nd[0]
    if any(t0.get(k) for k in ("anh", "am", "tai_lieu", "giong")):
        return None
    if any(d in chu for d in DAU_PHAN_KHAC) or GIONG.search(t0.get("noi_dung") or ""):
        return None
    m = KHOI_VIDEO.search(chu)
    if not m:
        return None
    ds = [l[2:].strip() for l in m.group(1).splitlines() if l.startswith("- ")]
    if len(ds) != 1 or not ds[0].lower().endswith(DUOI_VIDEO) or not os.path.isfile(ds[0]):
        return None
    yc = chu[:m.start()].strip()
    return {"video": ds[0], "yeu_cau": yc or (t0.get("noi_dung") or "").strip()}


def _ten_ngan(p):
    s = re.sub(r"[^a-z0-9]+", "-", os.path.splitext(os.path.basename(p))[0].lower()).strip("-")
    return ("v-" + s[-24:]).strip("-") or "video"


def _env(v, vid):
    env = D.env_con(STUDIO_VIEC=vid, HO_SO=v["ho_so"], QUY_TRINH_PHIEU=D.p_phieu(vid), QUY_TRINH_PHIEU2=D.p_phieu2(vid),
                    STUDIO_CHO_TOI_DA=str(CHO_TOI_DA))
    if v.get("che_do") == "nhanh":
        env.update(STUDIO_CHE_DO="nhanh", STUDIO_NHANH="1")
    return env


def chay_st(dc, vid, st, args, nhan):
    """chạy `st.py <args>` như AI vẫn chạy, nhưng MÁY tự chờ: rc 75 (vẫn chạy / chờ lượt máy nặng) → gọi lại, không tốn token.
    Dừng (bi_dung) → tắt tiến trình. → (rc, đầu ra) | None nếu bị dừng."""
    from dong_co import _giet_proc
    v = D.doc_viec(vid)
    env = _env(v, vid)
    ra_tong, lan = [], 0
    while not st["bi_dung"]:
        lan += 1
        try:
            p = subprocess.Popen([D.py_skill(), "v2/st.py", *args], cwd=D.SKILL, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 creationflags=D.KHONG_CUA_SO, **({} if D.WIN else {"start_new_session": True}))
        except OSError as e:
            return 127, f"không chạy được st.py: {e}"
        st["proc"] = p
        buf = []
        t = threading.Thread(target=lambda: buf.append(p.stdout.read().decode("utf-8", "replace")), daemon=True)
        t.start()
        while p.poll() is None:
            if st["bi_dung"]:
                _giet_proc(p)
                return None
            st["hoat_dong"] = time.time()
            time.sleep(2)
        t.join(10)
        out = "".join(buf)
        ra_tong.append(_bo_dong_cho(out) if p.returncode == 75 else out)
        if p.returncode != 75 or lan >= 40:
            return p.returncode, "".join(ra_tong)
        dc._bao_trang(vid, f"{nhan}: máy vẫn đang làm (máy tự chờ, không tốn lượt Claude)…")
    return None


CHO_RE = re.compile(r"^VẪN ĐANG CHẠY \(")


def _bo_dong_cho(out):
    """lượt chờ (mã 75): bỏ dòng «VẪN ĐANG CHẠY … chạy lại ĐÚNG lệnh» — máy đã tự chờ; để lại thì AI (không có Bash) đọc nhầm thành việc phải làm.
    Giữ nguyên mọi dòng nhật ký khác."""
    return "\n".join(l for l in out.splitlines() if not CHO_RE.match(l.strip())) + ("\n" if out.endswith("\n") else "")


def _ho_so(out):
    """bản tóm tắt bước đọc cho AI: bỏ dòng tiến độ máy (AI không cần)"""
    return "\n".join(l for l in out.splitlines() if not TIEN_DO.match(l))


def _du_an(vid):
    from dong_co import _du_an_cua
    ds = _du_an_cua(vid)
    return ds[-1] if ds else ""


LOI_TU_DUY = """[STUDIO — LUỒNG MỘT LẦN, LƯỢT TƯ DUY] Máy ĐÃ chạy bước 1 (`bat-dau` + `nhanh doc`) cho việc này. Dự án: {du_an}
Toàn bộ thứ bạn cần nằm trong HỒ SƠ VIDEO dưới đây (bản tóm tắt + quyết định kênh + từ điển công cụ + đường dẫn ảnh).
LƯỢT NÀY (khác các bước ở lời dặn): làm bước 2–4 trong MỘT lượt — đọc ảnh / tệp hồ sơ chỉ tới, tư duy (ghi `y_do`), rồi Write
`{du_an}/cong-thuc.json` MỘT lần (kênh chưa có quyết định → Write `{du_an}/quyet-dinh-kenh.json` trước).
ĐỌC SONG SONG — mỗi tin nhắn bạn gửi thêm là cả ngữ cảnh bị gửi lại (rất tốn): gửi MỌI lệnh Read cần trong CÙNG MỘT tin nhắn (các ảnh bảng
khung, bia-ung-vien.jpg, kho-video.jpg, các bảng mẫu đồ hoạ, ảnh mẫu nếu có, `{du_an}/doc/tu-va-lang.md` = mốc từng từ + CHỖ LẶNG THẬT để
đặt mép `cat`); rồi viết MỌI tệp (lớp riêng trong lop-rieng/ nếu có + cong-thuc.json) cũng trong một tin nhắn. Không đọc lại thứ đã có.
Bash lượt này CHỈ chạy được lệnh soi: `"{py}" v2/st.py nhanh khung --tu <giây gốc> --den <giây gốc> [--fps N] [--o-lon]`,
`"{py}" v2/st.py nhanh mau --id mau.<id>`, `"{py}" v2/st.py nhanh mat-na`, `"{py}" scripts/kieu_chu.py …` (đúng dạng này, không `cd`, không
nối lệnh) — KHÔNG chạy `nhanh tron` / `giao`: MÁY tự dựng ngay sau lượt này rồi gửi lại kết quả cho bạn nhìn.
Trường bỏ trống mà quyết định kênh không có → máy báo `thieu_truong` → nên điền đủ ngay.
Kết thúc lượt bằng 2–3 câu: đã chọn gì (màu, font, nhịp, nhạc) — chưa phải câu trả lời cuối cho người dùng.

YÊU CẦU NGƯỜI DÙNG:
{yeu_cau}

══════ HỒ SƠ VIDEO (đầu ra `nhanh doc`) ══════
{ho_so}
"""

DAU_RIENG = """[STUDIO] Bạn là ĐẠO DIỄN dựng video, chạy NGẦM sau Studio (app trên máy người dùng). Dự án: `{du_an}` · hồ sơ kênh `{ho_so}`.
Thư mục app: {skill} (đang ở đây) · Python: `{py}`.
Studio KHÔNG có gu: mọi lựa chọn hình/âm sinh ra từ video + yêu cầu + hồ sơ kênh; ý đồ của video này nằm ở `y_do` trong `{du_an}/cong-thuc.json`
— giữ đúng ý đồ đó. LUẬT: không đọc/sửa mã (.py) hay tài liệu của app; chỉ làm trong thư mục dự án. Không nhắc tên lõi/phiên bản nội bộ.
Hồ sơ video + TỪ ĐIỂN CÔNG CỤ (mọi trường của công thức, luật máy chặn): `{du_an}/doc/ho-so-ai.md` — cần trường nào thì Grep đúng mục đó, đừng đọc hết.
Mốc từng từ + chỗ lặng thật (giây gốc, cho mép `cat`): `{du_an}/doc/tu-va-lang.md`.
Bash CHỈ chạy được lệnh soi: `"{py}" v2/st.py nhanh khung --tu <giây gốc> --den <giây gốc> [--fps N] [--o-lon]` (rồi MỞ ảnh nó in),
`"{py}" v2/st.py nhanh mau --id mau.<id>`, `"{py}" v2/st.py nhanh mat-na` — đúng dạng này, không `cd`, không nối lệnh. Không chạy tron/giao:
MÁY tự dựng / giao sau lượt này. Mỗi tin nhắn bạn gửi thêm là cả ngữ cảnh bị gửi lại: gửi MỌI lệnh Read cần trong CÙNG MỘT tin nhắn.
"""

LOI_SUA = """[STUDIO — LUỒNG MỘT LẦN, SỬA LỖI MÁY {lan}/{toi_da}] Máy kiểm `cong-thuc.json` và CHẶN với các lỗi dưới đây. Sửa ĐÚNG các lỗi
đó trong `{du_an}/cong-thuc.json` (Read rồi Edit), giữ ý đồ (`y_do`). Kết thúc bằng 1 câu.

YÊU CẦU NGƯỜI DÙNG (để hiểu ý đồ):
{yeu_cau}

KẾT QUẢ MÁY:
{ra}
"""

LOI_NHIN = """[STUDIO — LUỒNG MỘT LẦN, LƯỢT NHÌN LẠI {lan}/{toi_da}] Máy đã DỰNG XONG (đầu ra `nhanh tron` dưới đây; ảnh soát nằm ở `{du_an}/dung/`).
Làm bước nhìn lại (máy tự dựng lại khi bạn sửa — không chạy tron):
{buoc_nhin}
Đọc `{du_an}/cong-thuc.json` (ý đồ `y_do` + các lớp) cùng các ảnh trên trong MỘT tin nhắn. Cần soi kỹ giây nào (mối cắt, lớp chữ, chuyển cảnh, bìa)
→ `"{py}" v2/st.py nhanh khung --tu <giây gốc> --den <giây gốc> [--fps N]` rồi MỞ ảnh nó in.
{lan_truoc}Rồi CHỌN MỘT trong hai, ghi đúng nhãn ở dòng ĐẦU câu trả lời:
- `[GIAO bia=<số bìa>]` — thành phẩm đạt; phần sau nhãn là CÂU TRẢ LỜI CUỐI cho người dùng, tiếng Việt (xưng "em", gọi người dùng là "anh" hoặc "chị" theo cách họ tự xưng trong tin nhắn — chưa rõ thì gọi "anh/chị"): video dài bao nhiêu;
  MỘT dòng «Em chọn: màu … vì …, font …, nhịp …, nhạc …» để họ sửa được; thời gian. Không hỏi lại. Lỗi máy thật không qua được → một dòng
  «LỖI CẦN BÁO NHÀ SẢN XUẤT: …» (chỉ cho lỗi máy thật).
- `[SỬA]` — cần sửa: Edit `{du_an}/cong-thuc.json` TRƯỚC khi trả lời (ghi ngắn đã sửa gì); máy dựng lại rồi gửi nhìn lần nữa{con_lai}.

YÊU CẦU NGƯỜI DÙNG:
{yeu_cau}

ĐẦU RA MÁY:
{ra}
"""


def _dau_loi(ra):
    """dấu của một lần máy chặn: các dòng DỪNG / ⛔ (bỏ số giây, số đo) — hai lần chặn cùng dấu = lượt sửa trước không sửa được"""
    ds = [re.sub(r"[-−]?\d+(?:[.,]\d+)?", "#", l.strip()) for l in str(ra or "").splitlines() if "DỪNG" in l or "⛔" in l]
    return "\n".join(sorted(set(ds)))


def _model_phu():
    """1.2.25 (anh duyệt 21/11): lượt SỬA LỖI MÁY CHẶN (phiên riêng, chỉ sửa đúng lỗi in ra) dùng mô hình rẻ — cài đặt `model_phu`
    (mặc định sonnet; "" hoặc "giong_chinh" = dùng mô hình như lượt chính). Lượt NHÌN LẠI giữ mô hình chính (phán thẩm mỹ)."""
    try:
        m = (D.cai_dat() or {}).get("model_phu", "sonnet")
    except Exception:
        m = "sonnet"
    return None if not m or m == "giong_chinh" else str(m)


def _goi_ai(dc, vid, chu, st, rieng=False, model=None, loai=None):
    """một lượt Claude qua đúng máy móc của động cơ (_lam: bản quyền, lỗi tạm, phiên, nhật ký lượt) với quyền của luồng một lần
    (đọc/ghi + Bash chỉ lệnh soi). rieng=True (1.2.24 B3): phiên Claude MỚI, ngữ cảnh gọn — cho lượt sửa lỗi máy / nhìn lại.
    → (ok, lời cuối) — ok=False khi lỗi / bị dừng / hết lượt (động cơ xử lý tiếp ở đường cũ)."""
    st["mot_lan_cong_cu"] = CONG_CU_MOT_LAN
    st["mot_lan_cho_phep"] = cho_phep()
    st["vai_trung_gian"] = True
    st["phien_rieng"] = bool(rieng)
    if model:
        st["model_rieng"] = model
    if loai:
        st["loai_luot"] = loai                       # 1.2.25: nhãn lượt cho số đo (tu_duy / sua / nhin)
    try:
        for lan in range(3):
            if not dc._lam(vid, chu, st, im_loi_tam=lan < 2):
                break
            if not dc._ngu(st, 20 + 7 * lan):
                return False, ""
    finally:
        for k in ("mot_lan_cong_cu", "mot_lan_cho_phep", "vai_trung_gian", "phien_rieng", "phien_rieng_id", "model_rieng", "loai_luot"):
            st.pop(k, None)
    if st["bi_dung"] or st.get("loai_loi") or not st.get("luot_ok") or st.get("dung_giua") or st.get("loi_khac"):
        return False, ""
    loi = st.get("loi_cuoi_ai") or ""
    return True, loi


def _ra_gon(out, n=6000):
    return _ho_so(out)[-n:]


def thu(dc, vid, chu, st):
    """→ None (không áp dụng) | ("xong", None) (đã giao) | ("tiep", lời cho đường cũ làm tiếp)."""
    try:
        v = D.doc_viec(vid)
    except Exception:
        return None
    dk = du_dieu_kien(v, chu)
    if not dk:
        return None
    if not dc._cong_ban_quyen(vid, st):
        return None
    from dong_co import BUOC_NHIN_NHANH, BUOC_NHIN_KY, _chu_tiep
    dc._tin(vid, "he_thong", "Luồng một lần: máy tự đọc video, Claude quyết công thức một lượt, máy dựng — "
                             "lúc máy làm không tốn lượt Claude.")

    def tiep(ly_do):
        du_an = _du_an(vid)
        return ("tiep", _chu_tiep(f"[STUDIO] Luồng một lần dừng giữa chừng: {ly_do} " + (f"Dự án đã có: `{du_an}` (máy đã đọc xong). " if du_an else "")
                                  + "Làm tiếp theo lời dặn (đủ công cụ) từ chỗ đang dở — KHÔNG làm lại phần đã xong."
                                  + ("" if v.get("phien") or D.doc_viec(vid).get("phien") else "\n\nYÊU CẦU GỐC:\n" + chu)))
    # 1) ĐỌC — máy
    dc._bao_trang(vid, "Máy đang đọc video (nghe lời, tìm mặt, cắt thô)…")
    kq = chay_st(dc, vid, st, ["bat-dau", _ten_ngan(dk["video"]), "--video", dk["video"], "--ho-so", v["ho_so"], "--yeu-cau", dk["yeu_cau"]],
                 "Mở dự án")
    if kq is None:
        return ("xong", None)
    if kq[0] != 0:
        if O_DAY_RE.search(kq[1]):
            return _bao_o_day(dc, vid, kq[1])
        return tiep(f"`bat-dau` báo lỗi (mã {kq[0]}): {kq[1][-600:]}")
    kq = chay_st(dc, vid, st, ["nhanh", "doc"], "Đọc video")
    if kq is None:
        return ("xong", None)
    du_an = _du_an(vid)
    if kq[0] != 0 or not du_an:
        if O_DAY_RE.search(kq[1]):
            return _bao_o_day(dc, vid, kq[1])
        return tiep(f"`nhanh doc` báo lỗi (mã {kq[0]}): {kq[1][-600:]}")
    dc._tin(vid, "cong_cu", "Máy đã đọc xong video")
    ho_so = _ho_so(kq[1])
    try:                                    # 1.2.24 (B3): hồ sơ + từ điển cho các lượt phiên riêng (Grep đúng mục, không gửi lại cả hồ sơ)
        with open(os.path.join(du_an, "doc", "ho-so-ai.md"), "w", encoding="utf-8") as f:
            f.write(ho_so)
    except OSError:
        pass
    py = D.py_skill()
    dau = DAU_RIENG.format(du_an=du_an, ho_so=v["ho_so"], skill=D.SKILL.replace("\\", "/"), py=py)
    # 2) TƯ DUY — AI một lượt (phiên CHÍNH của việc: đủ lời dặn + hồ sơ; người dùng nhắn sửa về sau resume phiên này)
    dc._bao_trang(vid, "Claude đang lên công thức (một lượt)…")
    ok, _ = _goi_ai(dc, vid, LOI_TU_DUY.format(du_an=du_an, yeu_cau=dk["yeu_cau"], ho_so=ho_so, py=py), st, loai="tu_duy")
    if not ok:
        return None if st["bi_dung"] else tiep("lượt tư duy của Claude chưa xong (lỗi / hết lượt / mạng).")
    sua = nhin = 0
    buoc_nhin = BUOC_NHIN_NHANH if v.get("che_do") == "nhanh" else BUOC_NHIN_KY
    lan_truoc = ""
    dau_loi_truoc, nang_mo_hinh = "", False      # 1.2.25: lượt sửa rẻ lặp đúng lỗi cũ → nâng lên mô hình chính
    cho_giao = None             # 1.2.24: lượt nhìn CUỐI đã sửa + ghi sẵn câu trả lời → lần dựng lại (qua mọi lần máy chặn) xong là giao
    while not st["bi_dung"]:
        # 3) DỰNG — máy
        dc._bao_trang(vid, "Máy đang dựng (không tốn lượt Claude)…")
        kq = chay_st(dc, vid, st, ["nhanh", "tron"], "Dựng")
        if kq is None:
            return ("xong", None)
        ra = kq[1]
        if "VIDEO ĐANG ĐƯỢC MỞ" in ra:
            return tiep("thành phẩm cũ đang được mở nên máy chưa thay được.")
        if DUNG_RE.search(ra):
            sua += 1
            if sua > SUA_TOI_DA:
                return tiep(f"máy vẫn chặn sau {SUA_TOI_DA} lần sửa. Lỗi máy lần cuối:\n{_ra_gon(ra, 3000)}")
            dc._tin(vid, "cong_cu", f"Máy chặn công thức — Claude sửa (lần {sua}/{SUA_TOI_DA})")
            # 1.2.25: lượt sửa dùng mô hình rẻ; nhưng máy chặn LẠI đúng lỗi cũ sau một lượt sửa → các lần sau dùng mô hình CHÍNH
            # (thử chat cũ 21/11: Sonnet 4 lần không sửa được một trường → hết lượt sửa → rơi đường nhiều lượt 3,4 triệu token)
            dau_loi = _dau_loi(ra)
            if dau_loi and dau_loi == dau_loi_truoc:
                nang_mo_hinh = True
            dau_loi_truoc = dau_loi
            ok, _ = _goi_ai(dc, vid, dau + LOI_SUA.format(lan=sua, toi_da=SUA_TOI_DA, du_an=du_an, ra=_ra_gon(ra), yeu_cau=dk["yeu_cau"]),
                            st, rieng=True, model=None if nang_mo_hinh else _model_phu(), loai="sua")
            if not ok:
                return None if st["bi_dung"] else tiep("lượt sửa lỗi của Claude chưa xong.")
            continue
        if kq[0] != 0:
            if O_DAY_RE.search(ra):
                return _bao_o_day(dc, vid, ra)
            return tiep(f"`nhanh tron` báo lỗi (mã {kq[0]}): {_ra_gon(ra, 1500)}")
        if cho_giao is not None:
            loi = cho_giao
        else:
            # 4) NHÌN LẠI — AI một lượt (phiên riêng)
            nhin += 1
            con = NHIN_TOI_DA - nhin
            dc._bao_trang(vid, "Claude đang nhìn lại thành phẩm…")
            cuoi = (" — ĐÂY LÀ LẦN CUỐI: máy dựng lại rồi GIAO LUÔN, nên sau phần sửa ghi thêm một dòng `[TRẢ LỜI bia=<số bìa>]` và ngay sau đó "
                    "CÂU TRẢ LỜI CUỐI cho người dùng (như ở nhãn GIAO)")
            ok, loi = _goi_ai(dc, vid, dau + LOI_NHIN.format(lan=nhin, toi_da=NHIN_TOI_DA, buoc_nhin=buoc_nhin, du_an=du_an, ra=_ra_gon(ra), py=py,
                                                             yeu_cau=dk["yeu_cau"], lan_truoc=lan_truoc,
                                                             con_lai=f" (còn {con} lần)" if con > 0 else cuoi), st, rieng=True, loai="nhin")
            if not ok:
                return None if st["bi_dung"] else tiep("lượt nhìn lại của Claude chưa xong.")
            lan_truoc = (f"Lượt nhìn lại trước (người soát khác) đã sửa và ghi: «{GIAO_RE.sub('', SUA_RE.sub('', loi or '')).strip()[:1200]}» — "
                         "kiểm xem các chỗ đó đã ổn chưa.\n")
            if not GIAO_RE.search(loi or "") and SUA_RE.search(loi or ""):
                dc._tin(vid, "cong_cu", "Claude sửa công thức sau khi nhìn — máy dựng lại")
                if con <= 0:
                    cho_giao = loi           # lần cuối: dựng lại (máy chặn thì vẫn sửa phiên riêng) rồi giao với câu đã ghi sẵn
                continue
        m = GIAO_RE.search(loi or "")
        m_tl = None if m else TRA_LOI_RE.search(loi or "")
        # 5) GIAO — máy
        bia = (m.group(1) if m and m.group(1) else (m_tl.group(1) if m_tl and m_tl.group(1) else "1"))
        dc._bao_trang(vid, "Máy đang giao video…")
        kq = chay_st(dc, vid, st, ["nhanh", "giao", "--bia", bia], "Giao")
        if kq is None:
            return ("xong", None)
        if kq[0] != 0:
            return tiep(f"`nhanh giao --bia {bia}` báo lỗi (mã {kq[0]}): {_ra_gon(kq[1], 1500)}")
        cau = GIAO_RE.sub("", loi or "").strip() if m else ((loi or "")[m_tl.end():].strip() if m_tl else "")
        if not cau:
            cau = "Video đã dựng xong và giao ra thư mục giao."
        dc._tin(vid, "claude", cau)
        return ("xong", None)
    return ("xong", None)
