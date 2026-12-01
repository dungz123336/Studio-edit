# -*- coding: utf-8 -*-
"""Động cơ AI — gọi Claude Code (`claude -p`) chạy ngầm trong thư mục dự án.

goi(prompt, du_an, anh=[], tiep=None, model=None, timeout=900, cho_lai=False) -> {"ma","text","session","giay","usd","loi","mo_lai","mo_lai_luc"}
    (1.2.23 T2-19: cho_lai=True tự chờ hết lượt / mạng rồi gọi lại, có trần). CHỈ còn công cụ người bán kiem_thu/hoc_vong.py gọi
    (không vào gói bán) — khi lời gọi Claude chuyển vào hoc_vong thì gỡ nốt goi/_goi_mot (E-17, xem bo-nao-ma/sua/dot2/W6.md).
_claude() / co_cli() / _mcp_rong() / _nhan_dien() — dùng chung cho Góp ý kênh (hoc/gop_y.py) và kho (kho/gan_nghia.py).
1.2.23 (E-17): đã GỠ đường điều phối cũ không ai gọi — luot_1 (+ prompt_luot1.md, ho_so_van_ban, AIChoLai, _nem_neu_cho và các hàm
dữ liệu prompt chỉ luot_1 dùng), luot_2 (duyệt + sửa), hoc (style-spec từ video mẫu, ghi đè <hồ sơ>/style-spec.json), chi_phi,
_kiem_doc_duoc, _kiem_style_spec, prompt_luot2.md / prompt_hoc.md. Studio dựng qua cau_noi + AI của Studio, không qua đây.
"""
import importlib.util, json, os, re, shutil, sys, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung

_CO = None          # tập cờ CLI tồn tại (đọc `claude --help` một lần)
# 1.2.23 (T2-19): 9 = AI dùng hết số bước (subtype error_max_turns) · 10 = tạm thời phía máy chủ (quá tải / giới hạn tốc độ / lỗi 5xx)
MA = {0: "ok", 1: "json_sai", 2: "het_luot", 3: "mang", 4: "qua_gio", 5: "khong_co_claude", 6: "dang_nhap", 7: "loi_khac", 8: "thieu_file",
      9: "het_buoc", 10: "tam_thoi"}
MA_CHO_LAI = (2, 3, 6, 10)                    # lỗi chờ được rồi làm tiếp (không phải lỗi công thức / lỗi máy)
_NGU = time.sleep                             # phép thử thay để không ngủ thật


def _claude():
    c = (chung.cau_hinh().get("ai") or {}).get("claude") or ""
    if c and os.path.exists(c):
        return c
    w = shutil.which("claude")
    if w:
        return w
    # npm toàn cục trên Windows
    for ung in (os.path.join(os.environ.get("APPDATA", ""), "npm", "claude.cmd"),
                os.path.join(os.environ.get("APPDATA", ""), "npm", "claude")):
        if ung and os.path.exists(ung):
            return ung
    return None


def co_cli():
    """tập cờ `claude --help` hỗ trợ (đọc một lần, lưu cache theo phiên bản)."""
    global _CO
    if _CO is not None:
        return _CO
    exe = _claude()
    if not exe:
        _CO = set()
        return _CO
    cache = os.path.join(chung.duong("nhat_ky"), "claude-co.json")
    _, ver, _ = chung.sh([exe, "--version"], timeout=60)
    ver = ver.strip()
    d = chung.doc_json(cache) or {}
    if d.get("ver") == ver and d.get("co"):
        _CO = set(d["co"])
        return _CO
    _, out, err = chung.sh([exe, "--help"], timeout=60)
    co = set(re.findall(r"(--[a-zA-Z][a-zA-Z0-9-]*)", out + err))
    _CO = co
    chung.ghi_json(cache, {"ver": ver, "co": sorted(co)})
    return _CO


def _mcp_rong():
    p = os.path.join(chung.duong("nhat_ky"), "mcp-rong.json")
    if not os.path.exists(p):
        chung.ghi_json(p, {"mcpServers": {}})
    return p


# ---------------------------------------------------------------- nhận diện lỗi (1.2.23 T2-19: DÙNG CHUNG bộ của studio/dong_co.py)
_NHAN_DIEN = None
# bộ DỰ PHÒNG khi không nạp được studio/dong_co.py (chạy lõi tách rời) — khớp theo từ (\b), không theo chuỗi con trần như bản cũ
_DP = (("het_luot", re.compile(r"usage limit|limit reached|out of (extra )?usage|session limit|weekly limit|hit your .{0,20}limit|\blimit\b.{0,40}\bresets?\b", re.I)),
       ("chua_dang_nhap", re.compile(r"not logged in|please (run )?/login|run /login|invalid api key|authentication_error|\b401\b|unauthori[sz]ed", re.I)),
       ("gioi_han_toc", re.compile(r"rate_limit_error|rate limit|\b429\b|too many requests", re.I)),
       ("qua_tai", re.compile(r"overloaded|\b529\b", re.I)),
       ("loi_mang", re.compile(r"ENOTFOUND|ECONNRESET|ECONNREFUSED|ETIMEDOUT|EAI_AGAIN|fetch failed|getaddrinfo|socket hang up|Connection error|\b(502|503|504)\b", re.I)),
       ("loi_may_chu", re.compile(r"API Error:?\s*5\d\d|internal server error|\bapi_error\b", re.I)))


def _dp_phan_loai(s):
    for loai, r in _DP:
        if r.search(s or ""):
            return loai
    return None


def _dp_gio_mo_lai(s):
    s = s or ""
    m = re.search(r"\|(\d{10})\b", s)
    if m:
        return float(m.group(1))
    m = re.search(r"resets?\s+in\s+((?:\d+\s*(?:days?|d|hours?|hrs?|h|minutes?|mins?|m)\b[\s,]*)+)", s, re.I)
    if m:
        g = sum(int(so) * (86400 if dv[0].lower() == "d" else 3600 if dv[0].lower() == "h" else 60)
                for so, dv in re.findall(r"(\d+)\s*(days?|d|hours?|hrs?|h|minutes?|mins?|m)\b", m.group(1), re.I))
        return time.time() + g if g else None
    m = re.search(r"resets?\s*(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", s, re.I)
    if m:
        h, mi, ap = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "").lower()
        h = h + 12 if ap == "pm" and h < 12 else 0 if ap == "am" and h == 12 else h
        if h > 23 or mi > 59:
            return None
        bay = time.localtime()
        den = time.mktime((bay.tm_year, bay.tm_mon, bay.tm_mday, h, mi, 0, 0, 0, -1))
        return den + 86400 if den <= time.time() else den
    return None


def _nhan_dien():
    """(phan_loai_loi, gio_mo_lai) của studio/dong_co.py — MỘT bộ nhận diện hết lượt / giờ mở lại cho cả Studio lẫn lõi.
    Nạp từ tệp (tên mô-đun riêng, không đụng `dong_co` của nơi khác); lỗi → bộ dự phòng, ghi nhật ký lý do."""
    global _NHAN_DIEN
    if _NHAN_DIEN is None:
        st = os.path.join(chung.SKILL, "studio")
        try:
            spec = importlib.util.spec_from_file_location("_studio_dong_co_nhan_dien", os.path.join(st, "dong_co.py"))
            them = st not in sys.path
            if them:
                sys.path.append(st)                       # studio/dong_co cần bac_si, du_lieu cạnh nó (APPEND: không che mô-đun của v3)
            try:
                m = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(m)
            finally:
                if them:
                    try:
                        sys.path.remove(st)
                    except ValueError:
                        pass
            _NHAN_DIEN = (m.phan_loai_loi, m.gio_mo_lai)
        except Exception as ex:
            chung.log(None, f"(lõi AI: không nạp được bộ nhận diện hết lượt của Studio ({type(ex).__name__}: {str(ex)[:160]}) — dùng bộ dự phòng)")
            _NHAN_DIEN = (_dp_phan_loai, _dp_gio_mo_lai)
    return _NHAN_DIEN


_LOAI_MA = {"het_luot": 2, "loi_mang": 3, "chua_dang_nhap": 6, "gioi_han_toc": 10, "qua_tai": 10, "loi_may_chu": 10}
_LOAI_CAU = {2: "AI hết lượt (giới hạn gói Claude)", 3: "Lỗi mạng khi gọi AI", 6: "Claude Code chưa đăng nhập / phiên đăng nhập hết hạn — chạy `claude` rồi /login",
             10: "Máy chủ Claude tạm thời quá tải / giới hạn tốc độ"}


def _phan_loai_loi(van_ban):
    """→ (mã, thông báo tiếng Việt, giờ mở lại dạng chữ | None). 1.2.23 (T2-19): dùng bộ nhận diện chung của Studio (khớp theo từ,
    hết lượt GÓI ≠ 429 theo phút); văn bản đưa vào chỉ là kênh LỖI (stderr / result khi is_error) — không quét câu trả lời thường của AI."""
    pl, gio = _nhan_dien()
    loai = pl(van_ban or "")
    ma = _LOAI_MA.get(loai, 7)
    if ma == 7:
        return 7, "Lỗi AI không rõ: " + (van_ban or "").strip()[-400:], None
    mo = None
    if ma == 2:
        try:
            ep = gio(van_ban or "")
        except Exception:
            ep = None
        mo = time.strftime("%H:%M %d/%m", time.localtime(ep)) if ep else None
    return ma, _LOAI_CAU[ma] + (f" — mở lại lúc {mo}" if mo else ""), mo


def _mo_lai_luc(van_ban):
    try:
        return _nhan_dien()[1](van_ban or "")
    except Exception:
        return None


def _phan_loai_kq(j, ma_thoat, err, out):
    """1.2.23 (T2-19): phân loại theo TRƯỜNG CÓ CẤU TRÚC của Claude Code (subtype, is_error, mã thoát, stderr) — không theo chữ trong câu
    trả lời thường. → (mã, thông báo, giờ mở lại dạng chữ | None, epoch | None)"""
    if isinstance(j, dict):
        sub = str(j.get("subtype") or "")
        if sub == "error_max_turns":
            return 9, f"AI dùng hết số bước cho phép ({j.get('num_turns')} bước) trước khi xong — chạy lại để làm tiếp phần còn thiếu", None, None
        kenh = (err or "") + " " + ((j.get("result") or "") if j.get("is_error") else "") + " " + sub
    else:
        kenh = (err or "") + " " + (out or "")
    m2, tb, mo = _phan_loai_loi(kenh)
    if m2 == 7 and isinstance(j, dict) and j.get("subtype") == "error_during_execution":
        tb = f"Claude Code lỗi khi chạy (error_during_execution, mã thoát {ma_thoat})" + (f": {err.strip()[-300:]}" if (err or "").strip() else "")
    return m2, tb, mo, (_mo_lai_luc(kenh) if m2 == 2 else None)


def _ghi_nhat_ky(du_an, muc):
    try:
        with open(os.path.join(du_an, "ai-nhat-ky.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(muc, ensure_ascii=False) + "\n")
    except Exception:
        pass


# ---------------------------------------------------------------- gọi claude
CHO_LUI_TAM = (30, 60, 120, 240, 480, 900, 900, 900)          # giây chờ trước mỗi lần gọi lại khi mạng / máy chủ tạm lỗi
CHO_LUI_HET_LUOT = (300, 600, 1200, 2400, 3600, 3600, 3600, 3600, 3600, 3600, 3600, 3600)   # hết lượt KHÔNG đọc được giờ mở lại (≤ 12 lần)
CHO_LUI_DANG_NHAP = (60, 120, 240)                             # phiên đăng nhập đang làm mới (OAuth refresh) — quá thì báo người dùng /login
CHO_HET_LUOT_TOI_DA = 8 * 86400                                # giờ mở lại xa hơn ngần này (đọc sai) → không chờ, báo rõ


def _ngu(giay, du_an, ly_do):
    """ngủ có nhật ký mỗi 10 phút (Studio/người dùng thấy lý do đang đứng; canh treo không giết nhầm)"""
    het = time.time() + max(0.0, giay)
    luc_log = 0.0
    while True:
        con = het - time.time()
        if con <= 0:
            return
        if time.time() - luc_log >= 600:
            chung.log(du_an, f"{ly_do} — còn chờ {con / 60:.0f} phút (tới {time.strftime('%H:%M %d/%m', time.localtime(het))})")
            luc_log = time.time()
        _NGU(min(60.0, con))


def goi(prompt, du_an, anh=None, tiep=None, model=None, timeout=900, buoc="ai", cho_lai=False):
    """chạy `claude -p` trong cwd=du_an. Prompt đưa qua stdin (tránh giới hạn dòng lệnh Windows).
    anh: đường dẫn ảnh AI cần mở bằng Read (ghi thêm vào cuối prompt nếu chưa có trong prompt).
    1.2.23 (T2-19): cho_lai=True → hết lượt thì CHỜ tới giờ mở lại (đọc từ thông báo; không đọc được thì lùi dần ≤ 12 lần), mạng / máy chủ
    tạm lỗi lùi dần ≤ 8 lần, đăng nhập đang làm mới ≤ 3 lần — rồi gọi lại CÙNG phiên (tiep). Mặc định False = hành vi cũ (trả ngay)."""
    kq = _goi_mot(prompt, du_an, anh=anh, tiep=tiep, model=model, timeout=timeout, buoc=buoc)
    if not cho_lai:
        return kq
    lan = {2: 0, 3: 0, 6: 0, 10: 0}
    tong_cho = 0.0
    while kq["ma"] in MA_CHO_LAI:
        ma = kq["ma"]
        bang = CHO_LUI_HET_LUOT if ma == 2 else CHO_LUI_DANG_NHAP if ma == 6 else CHO_LUI_TAM
        if ma == 2 and kq.get("mo_lai_luc"):
            cho = float(kq["mo_lai_luc"]) - time.time() + 60          # +1 phút: máy chủ mở lại đúng giờ ghi
            if cho > CHO_HET_LUOT_TOI_DA:
                chung.log(du_an, f"AI hết lượt: giờ mở lại đọc được quá xa ({cho / 86400:.1f} ngày) — không chờ")
                return kq
            cho = max(30.0, cho)
            if lan[2] >= len(CHO_LUI_HET_LUOT):
                return kq
        else:
            if lan[ma] >= len(bang):
                chung.log(du_an, f"AI vẫn lỗi ({MA[ma]}) sau {lan[ma]} lần chờ — dừng, báo rõ")
                return kq
            cho = float(bang[lan[ma]])
        lan[ma] += 1
        tong_cho += cho
        ly_do = f"{kq.get('loi') or MA[ma]} — tự chờ rồi gọi lại ({buoc}, lần {lan[ma]})"
        chung.log(du_an, f"⏸ {ly_do}: {cho / 60:.1f} phút")
        _ngu(cho, du_an, ly_do)
        kq = _goi_mot(prompt, du_an, anh=anh, tiep=tiep, model=model, timeout=timeout, buoc=buoc + "-lai")
    if tong_cho:
        kq["da_cho_giay"] = round(tong_cho, 1)
    return kq


def _chay_lenh(cmd, timeout, cwd, env, nhap):
    """1.2.23 (T2-11): chạy claude qua cau_noi.chay_co_han — hết giờ giết CẢ CÂY (claude → bash/công cụ), không treo chờ ống như subprocess.run"""
    try:
        import cau_noi as _CN
    except Exception as ex:
        chung.log(cwd, f"(không nạp được cau_noi.chay_co_han: {type(ex).__name__} — chạy bằng chung.sh)")
        return chung.sh(cmd, timeout=timeout, cwd=cwd, env=env, nhap=nhap)
    return _CN.chay_co_han(cmd, han=timeout, cwd=cwd, env=env, nhap=nhap, du_an=cwd, buoc="claude")


def _goi_mot(prompt, du_an, anh=None, tiep=None, model=None, timeout=900, buoc="ai"):
    exe = _claude()
    if not exe:
        return {"ma": 5, "text": "", "session": tiep, "giay": 0, "usd": 0, "loi": "Không tìm thấy lệnh `claude` (cài Claude Code: npm i -g @anthropic-ai/claude-code)", "mo_lai": None}
    co = co_cli()
    du_an = os.path.abspath(du_an)
    os.makedirs(du_an, exist_ok=True)
    anh = [a for a in (anh or []) if a and os.path.isfile(a)]
    them = [a for a in anh if a not in prompt]
    if them:
        prompt = prompt.rstrip() + "\n\n## Ảnh kèm (mở bằng Read)\n" + "\n".join("- " + a for a in them) + "\n"
    cfg = chung.cau_hinh().get("ai") or {}
    cmd = [exe, "-p", "--output-format", "json", "--permission-mode", "acceptEdits",
           "--add-dir", du_an, "--allowedTools", "Read,Write,Edit,Bash"]
    if "--tools" in co:
        cmd += ["--tools", "Read,Write,Edit,Bash,Glob,Grep"]
    if "--strict-mcp-config" in co and "--mcp-config" in co:
        cmd += ["--strict-mcp-config", "--mcp-config", _mcp_rong()]
    if "--disable-slash-commands" in co:
        cmd += ["--disable-slash-commands"]
    if "--permission-prompts" in co:
        cmd += ["--permission-prompts", "none"]
    if "--no-chrome" in co:
        cmd += ["--no-chrome"]
    model = model or cfg.get("model") or None
    if model:
        cmd += ["--model", model]
    if tiep:
        cmd += ["--resume", tiep]
    t0 = time.time()
    chung.log(du_an, f"gọi AI ({buoc}, {len(prompt)} ký tự{', tiếp phiên' if tiep else ''}{', model ' + model if model else ''})")
    env = {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "DISABLE_AUTOUPDATER": "1", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}
    ma, out, err = _chay_lenh(cmd, timeout, du_an, env, prompt.encode("utf-8"))
    giay = round(time.time() - t0, 1)
    kq = {"ma": 0, "text": "", "session": tiep, "giay": giay, "usd": 0.0, "loi": None, "mo_lai": None, "tho": None, "mo_lai_luc": None}
    if ma == 124:
        kq.update(ma=4, loi=f"AI chạy quá {timeout}s, đã dừng")
    j = None
    s = out.strip()
    if s:
        try:
            j = json.loads(s)
        except Exception:
            # có thể lẫn dòng khác trước JSON
            m = re.search(r"\{.*\}\s*$", s, re.S)
            if m:
                try:
                    j = json.loads(m.group(0))
                except Exception:
                    j = None
    if isinstance(j, list):
        j = next((x for x in reversed(j) if isinstance(x, dict) and x.get("type") == "result"), None)
    if isinstance(j, dict):
        kq["tho"] = {k: j.get(k) for k in ("subtype", "is_error", "num_turns", "duration_ms", "duration_api_ms", "stop_reason", "usage")}
        kq["text"] = j.get("result") or ""
        kq["session"] = j.get("session_id") or tiep
        kq["usd"] = float(j.get("total_cost_usd") or 0)
        if j.get("duration_ms"):
            kq["giay"] = round(j["duration_ms"] / 1000, 1)
        if j.get("is_error") or (j.get("subtype") and j.get("subtype") != "success"):
            m2, tb, mo, ep = _phan_loai_kq(j, ma, err, s)
            if kq["ma"] == 0:
                kq.update(ma=m2, loi=tb, mo_lai=mo, mo_lai_luc=ep)
    elif kq["ma"] == 0:
        if ma != 0 or not s:
            m2, tb, mo, ep = _phan_loai_kq(None, ma, err, s)
            kq.update(ma=m2, loi=tb, mo_lai=mo, mo_lai_luc=ep)
        else:
            kq["text"] = s
    if kq["ma"] == 0 and ma != 0 and not kq["text"]:
        m2, tb, mo, ep = _phan_loai_kq(None, ma, err, s)
        kq.update(ma=m2, loi=tb, mo_lai=mo, mo_lai_luc=ep)
    _ghi_nhat_ky(du_an, {"buoc": buoc, "ma": kq["ma"], "session": kq["session"], "usd": kq["usd"], "giay": kq["giay"],
                         "luc": time.strftime("%Y-%m-%d %H:%M:%S"), "loi": kq["loi"], "ky_tu_prompt": len(prompt), "tho": kq["tho"]})
    chung.log(du_an, f"AI xong ({buoc}): mã {kq['ma']} {MA.get(kq['ma'])}, {kq['giay']}s" + (f" — {kq['loi']}" if kq["loi"] else ""))
    return kq


if __name__ == "__main__":
    print("claude:", _claude())
    print("cờ:", sorted(co_cli()))
