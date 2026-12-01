# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.3.0 — LƯỢT AI NGỮ CẢNH SẠCH: một lần gọi Claude Code riêng, không mang lịch sử phiên dựng (200–300 nghìn token).

Dùng cho các việc cần ĐỌC KỸ một thứ, không cần cả phiên dựng: thủ thư bộ não (phân loại góp ý), biên kịch cắt thô,
phiên soát trước khi giao, tiếp nhận lô nhiều video. Lời gọi tự đủ; AI không có công cụ (hoặc chỉ Read ảnh trong thư mục cho phép).

Gọi được từ máy chủ Studio LẪN từ máy chủ công cụ (MCP) — cùng một cách dựng lệnh, cùng cổng AI (gói hoặc khoá API) với lượt chính.
Số đo token của lượt phụ được cộng vào việc (loại lượt = nhãn) để khách và người bán thấy đủ chi phí.
"""
import json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import du_lieu as D  # noqa: E402

TAT_CA_CONG_CU = "Bash,Read,Write,Edit,Glob,Grep,TodoWrite,WebFetch,WebSearch,NotebookEdit,Task,Agent,Skill"
TOI_DA_GIAY = 3600


def _log(*x):
    try:
        with open(os.path.join(D.DATA, "luot-phu.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(v) for v in x) + "\n")
    except OSError:
        pass


def tach_json(chu):
    """lấy object / mảng JSON đầu tiên trong câu trả lời (AI có thể bọc trong ```json … ``` hoặc viết lời dẫn). Không có → None"""
    chu = chu or ""
    m = re.search(r"```(?:json)?\s*([\[{].*?)```", chu, re.S)
    ung = [m.group(1)] if m else []
    for mo, dong in (("{", "}"), ("[", "]")):
        i = chu.find(mo)
        if i >= 0:
            sau, trong_chuoi, thoat = 0, False, False
            for j in range(i, len(chu)):
                c = chu[j]
                if trong_chuoi:
                    if thoat:
                        thoat = False
                    elif c == "\\":
                        thoat = True
                    elif c == '"':
                        trong_chuoi = False
                    continue
                if c == '"':
                    trong_chuoi = True
                elif c == mo:
                    sau += 1
                elif c == dong:
                    sau -= 1
                    if sau == 0:
                        ung.append(chu[i:j + 1])
                        break
    ung.sort(key=lambda s: -len(s))
    for s in ung:
        try:
            return json.loads(s)
        except ValueError:
            continue
    return None


def goi(loi, vid=None, nhan="phu", doc_duoc=None, model=None, toi_da_giay=TOI_DA_GIAY, ho_so=None):
    """MỘT lượt Claude ngữ cảnh sạch. `loi` = lời tự đủ. `doc_duoc` = các thư mục AI được Read (ảnh soi); bỏ trống = không công cụ nào.
    → {"ok", "chu" (câu trả lời), "loai_loi" (het_luot | loi_mang | … | None), "loi", "giay", "token"}. Không ném lỗi."""
    t0 = time.time()
    kq = {"ok": False, "chu": "", "loai_loi": None, "loi": "", "giay": 0.0, "token": 0}
    try:
        import bac_si, dong_co
    except Exception as e:
        kq["loi"] = f"không nạp được động cơ ({type(e).__name__}: {e})"
        return kq
    exe = os.environ.get("STUDIO_CLAUDE_EXE") or bac_si.tim_claude()
    if not exe:
        kq.update(loai_loi="loi_khoi_chay", loi="máy không tìm thấy Claude Code")
        return kq
    goc, qua_cmd = dong_co._lenh_goc(exe)
    gon = dong_co._co_gon(exe)
    dirs = [d for d in (doc_duoc or []) if d and os.path.isdir(d) and not (qua_cmd and dong_co.KY_TU_CMD.search(d))]
    cong_cu = "Read" if dirs else ""
    lenh = goc + ["-p", "--output-format", "json"]
    if "--tools" in gon:
        gon[gon.index("--tools") + 1] = cong_cu
    else:                                                   # bản Claude Code cũ không có --tools → chặn bằng danh sách cấm
        lenh += ["--disallowedTools", *[c for c in TAT_CA_CONG_CU.split(",") if c != cong_cu]]
    lenh += gon
    if cong_cu:
        lenh += ["--allowedTools", cong_cu]
        for d in dirs:
            lenh += ["--add-dir", d]
    cd = D.cai_dat()
    mdl = model or cd.get("model")
    if mdl:
        lenh += ["--model", mdl]
    if cd.get("effort"):
        lenh += ["--effort", cd["effort"]]
    env = D.env_con(DISABLE_AUTOUPDATER="1", CLAUDE_CODE_DISABLE_AUTO_MEMORY="1", CLAUDE_CODE_DISABLE_BACKGROUND_TASKS="1",
                    STUDIO_VIEC=vid, HO_SO=ho_so)
    if cd.get("cong_ai") == "api_key" and cd.get("khoa_api"):
        env["ANTHROPIC_API_KEY"] = cd["khoa_api"]
    else:
        env.pop("ANTHROPIC_API_KEY", None)
    cwd = os.path.join(D.DATA, "luot-phu")                  # thư mục trống: không CLAUDE.md, không tệp dự án nào lọt vào ngữ cảnh
    os.makedirs(cwd, exist_ok=True)
    try:
        p = subprocess.Popen(lenh, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd, env=env,
                             creationflags=D.KHONG_CUA_SO)
    except OSError as e:
        kq.update(loai_loi="loi_khoi_chay", loi=f"{type(e).__name__}: {e}")
        return kq
    try:
        out, err = p.communicate((loi or "").encode("utf-8"), timeout=toi_da_giay)
    except subprocess.TimeoutExpired:
        try:
            dong_co._giet_proc(p)
        except Exception:
            p.kill()
        kq.update(loai_loi="qua_gio", loi=f"lượt {nhan} quá {toi_da_giay} giây", giay=round(time.time() - t0, 1))
        _log(nhan, vid, "QUÁ GIỜ")
        return kq
    kq["giay"] = round(time.time() - t0, 1)
    m = None
    for dong in reversed((out or b"").decode("utf-8", "replace").strip().splitlines()):
        try:
            x = json.loads(dong)
        except ValueError:
            continue
        if isinstance(x, dict) and x.get("type") == "result":
            m = x
            break
        if isinstance(x, list):                              # một số bản in cả mảng sự kiện
            m = next((y for y in reversed(x) if isinstance(y, dict) and y.get("type") == "result"), None)
            if m:
                break
    loi_tho = (err or b"").decode("utf-8", "replace")[-600:]
    if not m:
        kq["loai_loi"] = dong_co.phan_loai_loi(loi_tho) or "loi_khac"
        kq["loi"] = loi_tho or f"Claude Code thoát mã {p.returncode} không có kết quả"
        _log(nhan, vid, "KHÔNG KẾT QUẢ", kq["loi"][:200])
        return kq
    kq["chu"] = str(m.get("result") or "")
    u = m.get("usage") if isinstance(m.get("usage"), dict) else {}
    try:
        vao, dd, gd, ra = (int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens"))
    except (TypeError, ValueError):
        vao = dd = gd = ra = 0
    kq["token"] = vao + dd + gd + ra
    if not vid:                                  # 1.4.2 (L07-13): lượt nền (thủ thư, gom não, kỹ thuật viên) → sổ chi phí nền, hiện ở tab Token
        try:
            import json as _j
            with open(os.path.join(D.DATA, "token-nen.jsonl"), "a", encoding="utf-8") as f_:
                f_.write(_j.dumps({"luc": time.time(), "nhan": nhan, "token": kq["token"], "doc_dem": dd, "ghi_dem": gd, "vao": vao, "ra": ra,
                                   "model": str(mdl or "")[:60]}, ensure_ascii=False) + "\n")
        except Exception as e:
            _log("ghi token nền hỏng:", e)
    if vid:
        try:
            D.ghi_luot(vid, m, {"token": kq["token"], "doc_dem": dd, "ghi_dem": gd, "vao": vao, "ra": ra, "so_goi": int(m.get("num_turns") or 1),
                                "ngu_canh_max": vao + dd + gd, "ngu_canh_cuoi": 0, "model": str(mdl or "")[:60], "loai": nhan,
                                "phien_moi": True, "phien_rieng": True})
        except Exception as e:
            _log("ghi lượt phụ hỏng:", e)
    if m.get("is_error"):
        kq["loai_loi"] = dong_co.phan_loai_loi(kq["chu"]) or "loi_khac"
        kq["loi"] = kq["chu"][-600:]
        _log(nhan, vid, "LỖI", kq["loai_loi"], kq["loi"][:200])
        return kq
    kq["ok"] = True
    _log(nhan, vid, f"xong {kq['giay']} s, {kq['token']} token")
    return kq


def goi_json(loi, kiem=None, lan=2, **kv):
    """gọi và lấy JSON. `kiem(o)` → None nếu đúng khuôn, hoặc câu nói rõ sai gì: máy gửi lại MỘT lần kèm câu đó (AI đổi phiên bản có thể
    lệch khuôn). → (object | None, kq lượt cuối)"""
    nhac = ""
    kq = {"ok": False}
    for _ in range(max(1, lan)):
        kq = goi(loi + nhac, **kv)
        if not kq["ok"]:
            return None, kq
        o = tach_json(kq["chu"])
        sai = "câu trả lời không có JSON đọc được" if o is None else (kiem(o) if kiem else None)
        if not sai:
            return o, kq
        nhac = ("\n\n[MÁY] Câu trả lời trước của bạn SAI KHUÔN: " + str(sai)[:800] + "\nTrả lời lại CHỈ bằng JSON đúng khuôn đã nêu, "
                "không thêm lời dẫn.")
        kq["loi"] = str(sai)[:800]
    kq["ok"] = False
    kq["loai_loi"] = "sai_khuon"
    return None, kq
