# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.2.25 — VÒNG ĐỜI PHIÊN CLAUDE của một việc (chat).

Đo khách HC 21/11 (73 phiên, 1 545 triệu token / tháng): từ 1.2.21 mỗi chat bám MỘT phiên Claude suốt 1–2 tuần; mô hình cửa sổ ~1 triệu
token nên Claude Code chỉ tự nén ở ~967 nghìn → không bao giờ nén; ngữ cảnh 300–700 nghìn → cùng một việc tốn 2,4 triệu (phiên mới)
→ 10,6 triệu token (phiên ≥ 400 nghìn), vì MỖI lần gọi gửi lại cả lịch sử.

Cách làm (anh duyệt 21/11: ngưỡng 150 nghìn, /compact là đường phụ):
- Tin có VIDEO MỚI (không nhắc tới video/bản trước) trong chat đã có phiên → phiên MỚI + BẢN BÀN GIAO do máy dựng (dự án đã có + ý đồ, điều người dùng
  dặn cho về sau, vài tin gần nhất) — không chép lịch sử chat.
- Tin SỬA (không video mới) mà ngữ cảnh ≥ ngưỡng → thử `/compact` phiên cũ (giữ ngữ cảnh video đang sửa); nén hỏng → phiên mới + bàn giao.
- Lưới đỡ cuối: CLAUDE_CODE_AUTO_COMPACT_WINDOW (Claude Code tự nén ở ~200 nghìn thay vì ~967 nghìn) — đặt ở dong_co._lam.
- Phiên cũ KHÔNG xoá: lưu `phien_cu[]` trong việc để tra.
- Ghi nhớ tự động của Claude Code tách THEO KÊNH (`autoMemoryDirectory` = nao/ca-nhan/<hồ sơ>/ghi-nho-ai/, chép một lần từ ghi nhớ chung
  cũ để không mất điều AI đã học) — trước đây mọi kênh dùng chung một MEMORY.md theo thư mục app.
Cài đặt: `nguong_phien` (số token, 0 = tắt làm mới phiên), `nen_phien` (false = không thử /compact, đổi phiên luôn), `ghi_nho_ai`
("tat" = tắt ghi nhớ tự động trong phiên Studio).
"""
import json, os, re, shutil, time

import du_lieu as D

NGUONG = 150_000                 # ngữ cảnh phiên chính (token) từ đó tin mới được làm mới phiên
# 1.2.25: bản đầu chỉ đổi phiên cho video mới khi phiên ≥ 30 nghìn. E2E 21/11: phiên vừa nén còn 19 nghìn → video 3 ở lại phiên cũ, đi
# đường nhiều lượt 27 lần gọi = 2,88 triệu token (video đi luồng một lần ở phiên mới: ~1,3 triệu). Thứ đắt là ĐƯỜNG NHIỀU LƯỢT, không
# phải ngữ cảnh đầu → video mới KHÔNG nhắc tới việc cũ thì luôn đổi phiên (bàn giao giữ dự án + lời dặn) để được đi luồng một lần.
NGUONG_VIDEO_MOI = 0
CUA_SO_NEN = "200000"            # CLAUDE_CODE_AUTO_COMPACT_WINDOW (tài liệu Claude Code: tối thiểu 100 000)
KHOI_VIDEO = re.compile(r"File video người dùng vừa thả vào Studio")
THUONG_TRUC = re.compile(r"(?<!\w)(từ giờ|từ nay|từ lần sau|lần sau|về sau|sau này|luôn luôn|mặc định|mọi video|tất cả (?:các )?video|"
                         r"video nào cũng|các video sau|nhớ (?:là|giúp|cho|giùm)|kênh này luôn)(?!\w)", re.I)
NEN_LENH = ("/compact Giữ lại: hồ sơ kênh đang dùng; đường dẫn các thư mục dự án của chat này; với video gần nhất: ý đồ (y_do), các lựa chọn "
            "màu/font/nhịp/nhạc/bìa và những chỗ người dùng đã yêu cầu sửa; MỌI điều người dùng dặn áp cho về sau; lỗi máy đang gặp và "
            "cách đã thử. Bỏ: nội dung ảnh, kết quả lệnh dài, các bước đã xong.")


def thu_muc_phien_ai():
    """~/.claude/projects/<thư mục app mã hoá> — Claude Code ghi nhật ký phiên ở đây (cwd = thư mục app); như don_rac.thu_muc_phien_ai"""
    goc = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    return os.path.join(goc, "projects", re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(D.SKILL)))


def _duoi_tep(p, n=6_000_000):
    """các dòng cuối của tệp nhật ký phiên (đọc ≤ n byte cuối — phiên lớn tới hàng trăm MB)"""
    try:
        with open(p, "rb") as f:
            f.seek(0, 2)
            co = f.tell()
            f.seek(max(0, co - n))
            du = f.read()
    except OSError:
        return []
    ds = du.split(b"\n")
    if co > n:
        ds = ds[1:]                                   # dòng đầu bị cắt giữa chừng
    return ds


def _ngu_canh_usage(u):
    try:
        return int(u.get("input_tokens") or 0) + int(u.get("cache_creation_input_tokens") or 0) + int(u.get("cache_read_input_tokens") or 0)
    except (TypeError, ValueError, AttributeError):
        return 0


def ngu_canh_phien(sid):
    """ngữ cảnh (token) ở lần gọi CUỐI của phiên, đọc từ nhật ký Claude Code. Phiên vừa nén (mốc compact_boundary sau lần gọi cuối) → 0.
    Không có nhật ký → None."""
    if not sid or not re.fullmatch(r"[0-9a-fA-F-]{8,64}", str(sid)):
        return None
    p = os.path.join(thu_muc_phien_ai(), f"{sid}.jsonl")
    if not os.path.isfile(p):
        return None
    for dong in reversed(_duoi_tep(p)):
        if b"compact_boundary" in dong:
            return 0
        if b'"assistant"' not in dong or b'"usage"' not in dong:
            continue
        try:
            o = json.loads(dong.decode("utf-8", "replace"))
        except ValueError:
            continue
        m = o.get("message") if isinstance(o, dict) else None
        if o.get("type") == "assistant" and isinstance(m, dict) and m.get("model") != "<synthetic>" and isinstance(m.get("usage"), dict):
            n = _ngu_canh_usage(m["usage"])
            if n:
                return n
    return None


def moc_nen(sid, sau_luc):
    """mốc nén (compact_boundary) ghi sau thời điểm `sau_luc` (epoch giây) → compactMetadata của mốc ({} nếu không đọc được); None nếu không có.
    compactMetadata có preTokens (ngữ cảnh Claude đọc để tóm tắt) + durationMs — bản ghi `result` của lượt /compact có usage = 0."""
    if not sid:
        return None
    p = os.path.join(thu_muc_phien_ai(), f"{sid}.jsonl")
    for dong in reversed(_duoi_tep(p, 2_000_000)):
        if b"compact_boundary" not in dong:
            continue
        try:
            o = json.loads(dong.decode("utf-8", "replace"))
            ts = o.get("timestamp") or ""
            import datetime
            t = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
        except Exception:
            return {}                                 # có mốc mà không đọc được giờ → coi như vừa nén (chỉ đọc 2 MB cuối)
        if t < sau_luc - 5:
            return None
        md = o.get("compactMetadata")
        return md if isinstance(md, dict) else {}
    return None


def co_moc_nen(sid, sau_luc):
    """phiên có mốc nén (compact_boundary) ghi sau thời điểm `sau_luc` (epoch giây) không"""
    return moc_nen(sid, sau_luc) is not None


def so_do_nen(sid, sau_luc):
    """1.2.25: SỐ ĐO lượt nén. Lượt /compact báo usage = 0 (đo 21/11) nhưng thật ra Claude đọc cả phiên một lần để tóm tắt →
    ƯỚC TÍNH từ preTokens của mốc nén: token ≈ preTokens, 1 lần gọi. → dict ghép vào so_do, {} khi không đọc được."""
    try:
        md = moc_nen(sid, sau_luc) or {}
        pre = int(md.get("preTokens") or 0)
    except (TypeError, ValueError):
        return {}
    if pre <= 0:
        return {}
    return {"token": pre, "vao": pre, "so_goi": 1, "ngu_canh_max": pre, "uoc_tinh": True}


def ngu_canh_viec(v):
    """ngữ cảnh hiện tại của phiên chính của việc: số đo lượt gần nhất (cùng phiên) hoặc đọc nhật ký phiên (bản cũ không ghi số đo)"""
    sid = v.get("phien")
    if not sid:
        return 0
    if v.get("ngu_canh_phien") == sid and isinstance(v.get("ngu_canh"), (int, float)):
        return int(v["ngu_canh"])
    n = ngu_canh_phien(sid)
    return int(n or 0)


def _cd():
    try:
        return D.cai_dat() or {}
    except Exception:
        return {}


def nguong():
    try:
        n = int(float(_cd().get("nguong_phien", NGUONG)))
    except (TypeError, ValueError):
        n = NGUONG
    return 0 if n <= 0 else max(n, 40_000)


def can_lam_moi(v, chu):
    """→ (lý do, ngữ cảnh) khi tin mới nên đi phiên mới / nén; None khi giữ phiên.
    lý do: 'video_moi' (đổi phiên luôn) | 'ngu_canh' (thử nén trước, hỏng thì đổi phiên)."""
    if not v.get("phien"):
        return None
    ng = nguong()
    if not ng:
        return None
    nc = ngu_canh_viec(v)
    m = KHOI_VIDEO.search(chu or "")
    if m and nc >= min(NGUONG_VIDEO_MOI, ng) and not _noi_viec_cu(chu[:m.start()]):
        return ("video_moi", nc)
    if nc >= ng:
        return ("ngu_canh", nc)
    return None


def _noi_viec_cu(chu):
    """lời khách nhắc tới video / bản trước («ghép vào video trước», «làm b-roll cho…») → giữ phiên (cần ngữ cảnh việc cũ).
    Dùng CHUNG bộ nhận của luồng một lần (mot_lan.LIEN_QUAN_CU) để hai nơi quyết định khớp nhau."""
    try:
        import mot_lan
        return bool(mot_lan.LIEN_QUAN_CU.search(chu or ""))
    except Exception:
        return False


def thu_nen():
    return _cd().get("nen_phien", True) is not False


def _y_do(d):
    ct = D.doc_json(os.path.join(d, "cong-thuc.json"), {}) or {}
    y = ct.get("y_do") if isinstance(ct, dict) else None
    if not y:
        return ""
    s = y if isinstance(y, str) else json.dumps(y, ensure_ascii=False)
    return re.sub(r"\s+", " ", s).strip()


def ban_giao(v, du_an):
    """BẢN BÀN GIAO cho phiên mới (máy dựng, vài nghìn token): dự án đã có + ý đồ, điều người dùng dặn cho về sau, tin gần nhất,
    câu trả lời gần nhất. Không chép lịch sử chat; chi tiết video cũ nằm trong thư mục dự án."""
    tin = [t for t in (v.get("tin") or []) if isinstance(t, dict)]
    nd = [t for t in tin if t.get("vai") == "nguoi_dung" and str(t.get("noi_dung") or "").strip()]
    if nd:
        nd = nd[:-1]                                  # tin cuối = yêu cầu đang gửi (đã nằm dưới bàn giao)
    dan = [t for t in nd if THUONG_TRUC.search(str(t.get("noi_dung")))]
    cuoi_ai = next((str(t.get("noi_dung") or "") for t in reversed(tin) if t.get("vai") == "claude"), "")
    dong = ["[STUDIO] BÀN GIAO — chat này đã làm việc từ trước. Studio mở phiên Claude MỚI cho gọn (phiên cũ quá dài: mỗi lần gọi gửi lại "
            "cả lịch sử, rất tốn). Dưới đây là những gì máy biết về chat này. Không làm lại video đã giao trừ khi người dùng bảo; cần chi tiết "
            "video cũ thì mở `cong-thuc.json` / phiếu trong thư mục dự án đó (không cần cả lịch sử chat)."]
    if du_an:
        dong.append("Dự án đã có trong chat này (cũ → mới):")
        for d in du_an[-8:]:
            y = _y_do(d)
            dong.append(f"- `{d}`" + (f" — ý đồ: {y[:350]}" if y else ""))
    if dan:
        dong.append("Người dùng từng DẶN áp cho về sau (giữ đúng). Điều áp cho CẢ KÊNH mà quyết định / góp ý kênh chưa có → ghi một lần qua "
                    "`v2/st.py gop-y \"<câu của họ>\"` để các phiên sau tự có:")
        for t in dan[-12:]:
            dong.append("- «" + re.sub(r"\s+", " ", str(t["noi_dung"])).strip()[:400] + "»")
    gan = [t for t in nd[-5:] if t not in dan]
    if gan:
        dong.append("Các tin gần nhất của người dùng (cũ → mới):")
        for t in gan:
            dong.append("- «" + re.sub(r"\s+", " ", str(t["noi_dung"])).strip()[:400] + "»")
    if cuoi_ai.strip():
        dong.append("Câu trả lời gần nhất của bạn trong chat: «" + cuoi_ai.strip()[:1200] + "»")
    return "\n".join(dong)


def ghi_xoay(x, ly_do, nc):
    """(trong D.sua_viec) phiên chính → phien_cu[], việc chờ phiên mới có bàn giao"""
    if x.get("phien"):
        x.setdefault("phien_cu", []).append({"phien": x["phien"], "luc": time.time(), "ngu_canh": int(nc or 0), "ly_do": ly_do})
        x["phien_cu"] = x["phien_cu"][-30:]
    x["phien"] = None
    x["ngu_canh"] = 0
    x["ngu_canh_phien"] = None
    x["ban_giao"] = True


# ───────────── ghi nhớ tự động theo kênh ─────────────

def tep_cai_dat(ho_so):
    """--settings cho phiên Studio của kênh: ghi nhớ tự động của Claude Code nằm ở nao/ca-nhan/<hồ sơ>/ghi-nho-ai/.
    Lần đầu: chép ghi nhớ CHUNG cũ (~/.claude/projects/<app>/memory/) vào — không mất điều AI đã học trước 1.2.25.
    → đường dẫn tệp cài đặt | None (tắt / lỗi → Claude Code dùng mặc định như bản cũ)"""
    if not ho_so or not re.fullmatch(r"[\w.-]{1,80}", str(ho_so)):
        return None
    try:
        thu = os.path.join(D.CN, ho_so, "ghi-nho-ai")
        os.makedirs(thu, exist_ok=True)
        dau = os.path.join(thu, ".da-chep-ghi-nho-cu")
        if not os.path.exists(dau):
            cu = os.path.join(thu_muc_phien_ai(), "memory")
            if os.path.isdir(cu):
                for ten in os.listdir(cu):
                    a, b = os.path.join(cu, ten), os.path.join(thu, ten)
                    if os.path.isfile(a) and not os.path.exists(b) and ten.lower().endswith(".md"):
                        shutil.copy2(a, b)
            with open(dau, "w", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S"))
        tep = os.path.join(D.DATA, "claude-cai-dat", f"{ho_so}.json")
        os.makedirs(os.path.dirname(tep), exist_ok=True)
        moi = {"autoMemoryDirectory": thu.replace("\\", "/")}
        if D.doc_json(tep, None) != moi:
            with open(tep, "w", encoding="utf-8") as f:
                json.dump(moi, f, ensure_ascii=False)
        return tep
    except OSError:
        return None


def tat_ghi_nho():
    return str(_cd().get("ghi_nho_ai") or "").lower() in ("tat", "tắt", "off", "false", "0")
