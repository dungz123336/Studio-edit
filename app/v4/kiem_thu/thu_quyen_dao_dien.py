#!/usr/bin/env python3
"""1.4.0 (rà soát C1) — kiểm CHUỖI LỆNH Claude của việc «Đạo diễn kênh» (loai dao_dien): bắt đúng lệnh dong_co._lam() dựng
(chặn Popen, không mở Claude thật) rồi soát:
  · --allowedTools KHÔNG có Bash trần / Write trần / Edit trần — Bash chỉ đúng script dao-dien/scripts, ghi chỉ Bộ não của hồ sơ này
    + thư mục kết quả của việc này;
  · --disallowedTools chặn đọc cau-hinh.json, NGUOI-BAN, .nguoi-ban.json, .ban-quyen.json, cai-dat.json;
  · --tools vẫn có WebSearch, WebFetch; không bật ghi nhớ tự động (N6).
Chạy: python v4/kiem_thu/thu_quyen_dao_dien.py"""
import sys as _sys_u8  # 1.4.2 (L07-17): console cp1252 → in tiếng Việt / ✓ không nổ UnicodeEncodeError
for _l in (_sys_u8.stdout, _sys_u8.stderr):
    try:
        _l.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import os, shutil, sys, tempfile

APP = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
TAM = tempfile.mkdtemp(prefix="thu-quyen-dd-")
os.environ["STUDIO_DATA"] = TAM
sys.path.insert(0, os.path.join(APP, "studio"))
import du_lieu as D            # noqa: E402
import dao_dien_kenh as K      # noqa: E402
import dong_co                 # noqa: E402

loi = []


def kiem(ten, dk, them=""):
    print(("  ✓ " if dk else "  ✗ ") + ten + (f" — {them}" if them and not dk else ""))
    if not dk:
        loi.append(ten)


def doc_co(lenh, co):
    """các giá trị đi sau cờ `co` (tới cờ kế tiếp)"""
    ra = []
    for i, x in enumerate(lenh):
        if x == co:
            for y in lenh[i + 1:]:
                if y.startswith("--"):
                    break
                ra.append(y)
    return ra


try:
    HS = "thu-quyen-dd"
    v = D.tao_viec(HS, "Đạo diễn thử", loai=K.LOAI)
    vid = v["id"]
    bat = {}

    class _Chan(Exception):
        pass

    def popen_gia(lenh, **kw):
        bat["lenh"], bat["env"] = list(lenh), dict(kw.get("env") or {})
        raise OSError("chặn trong bài kiểm — không mở Claude thật")

    dc = dong_co.DongCo.__new__(dong_co.DongCo)          # không chạy __init__ (không mở luồng nền)
    dc.khoa = __import__("threading").RLock()
    dc.chay = {}
    dc.exe = dong_co.bac_si.tim_claude() or shutil.which("claude") or "claude"
    dong_co._co_gon(dc.exe)                               # đọc `claude --help` TRƯỚC khi chặn Popen (subprocess.run cũng dùng Popen)
    dong_co.subprocess.Popen = popen_gia
    st = {"bi_dung": False, "v4": False, "dd": True}
    try:
        dc._lam(vid, "Viết kịch bản hôm nay", st)
    except Exception as e:                                  # lỗi khác ngoài Popen bị chặn → in ra để biết
        kiem("dựng được lệnh (không lỗi trước Popen)", False, f"{type(e).__name__}: {e}")
    lenh = bat.get("lenh") or []
    kiem("bắt được lệnh Claude của việc Đạo diễn", bool(lenh), str(st.get("loi_tho")))
    if lenh:
        cho = doc_co(lenh, "--allowedTools")
        cam = doc_co(lenh, "--disallowedTools")
        tools = doc_co(lenh, "--tools")
        print("  · allowedTools:", len(cho), "mục · disallowedTools:", len(cam), "mục · tools:", tools)
        kiem("không có Bash trần trong --allowedTools", not any(x == "Bash" or x.startswith("Bash,") or ",Bash" in x for x in cho), str(cho[:3]))
        kiem("mọi luật Bash đều là script dao-dien/scripts", all(("dao-dien/scripts/" in x) for x in cho if x.startswith("Bash(")))
        sc = {s for s in K.SCRIPT_DD if any(f"dao-dien/scripts/{s}:*" in x for x in cho)}
        kiem("cho đủ script lời dặn / SKILL gọi (doc_video, ve_the, tao_lich_nhac, kiem_tra)", sc == set(K.SCRIPT_DD), str(sc))
        kiem("không cho lay_phieu.py (Studio không dùng)", not any("lay_phieu" in x for x in cho))
        kiem("không có Write / Edit trần", not any(x in ("Write", "Edit") or x.startswith(("Write,", "Edit,")) for x in cho))
        ghi = [x for x in cho if x.startswith(("Write(", "Edit("))]
        bn = f"nao/ca-nhan/{HS}/{K.TEN_BO_NAO}"
        kiem("Write/Edit chỉ Bộ não của hồ sơ này + thư mục kết quả của việc này",
             bool(ghi) and all(x[x.index("(") + 1:-1] == bn or x[x.index("(") + 1:-1].endswith(f"dao-dien/{vid}/**") for x in ghi), str(ghi))
        kiem("Edit được Bộ não (luật Edit áp cả Write)", f"Edit({bn})" in cho)
        kiem("không có Bash trần qua dấu phẩy (--allowedTools 'Bash,Read…')", not any(x.split(",")[0] == "Bash" for x in cho))
        for t in ("cau-hinh.json", "NGUOI-BAN", ".nguoi-ban.json", ".ban-quyen.json"):
            kiem(f"cấm đọc {t}", f"Read({t})" in cam)
        kiem("cấm đọc cai-dat.json của dữ liệu Studio", any(x.startswith("Read(") and x.endswith("cai-dat.json)") for x in cam), str(cam[-6:]))
        kiem("--tools có WebSearch + WebFetch", bool(tools) and "WebSearch" in tools[0] and "WebFetch" in tools[0], str(tools))
        kiem("vẫn chặn ghi mã gói (KHOA_GHI)", "Write(studio/**)" in cam and "Edit(dao-dien/**)" in cam)
        kiem("N6: không truyền --settings (ghi nhớ tự động của kênh)", "--settings" not in lenh)
        kiem("N6: tắt ghi nhớ tự động (CLAUDE_CODE_DISABLE_AUTO_MEMORY=1)", bat["env"].get("CLAUDE_CODE_DISABLE_AUTO_MEMORY") == "1")
    # việc dựng thường KHÔNG bị đổi: lệnh không có luật Đạo diễn
    c2, m2 = K.quyen_cong_cu("kenh-x", "viec-y", py="C:/py.exe", goc_app="C:/app", data="Q:/du lieu")       # ổ giả Q: — gói khách cấm chuỗi ổ thật của máy người bán
    kiem("thư mục dữ liệu ngoài thư mục nhà → mẫu //<ổ>/…", "Edit(//q/du lieu/dao-dien/viec-y/**)" in c2, str([x for x in c2 if "viec-y" in x]))
finally:
    shutil.rmtree(TAM, ignore_errors=True)

print("ĐẠT" if not loi else f"CHƯA ĐẠT: {len(loi)} mục — " + "; ".join(loi))
sys.exit(1 if loi else 0)
