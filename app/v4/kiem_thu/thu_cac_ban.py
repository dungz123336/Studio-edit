#!/usr/bin/env python3
"""GenOS 1.3.x — kiểm studio/cac_ban.py: giao lại giữ bản trước, thẻ video cũ trỏ đúng bản đã giữ. Chạy: python v4/kiem_thu/thu_cac_ban.py"""
import sys as _sys_u8  # 1.4.2 (L07-17): console cp1252 → in tiếng Việt / ✓ không nổ UnicodeEncodeError
for _l in (_sys_u8.stdout, _sys_u8.stderr):
    try:
        _l.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import os, shutil, sys, tempfile, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "studio"))
import cac_ban  # noqa: E402

d = tempfile.mkdtemp()
try:
    dst = os.path.join(d, "v.mp4")
    open(dst, "w").write("ban1"); t1 = time.time() - 100; os.utime(dst, (t1, t1))
    v = {"tin": [{"vai": "video", "tep": dst, "luc": t1 + 5}]}
    src = os.path.join(d, "moi.mp4"); open(src, "w").write("ban2-khac")
    g = cac_ban.giu(dst, src)
    assert g and open(g).read() == "ban1", "giao lại phải giữ bản trước"
    os.replace(src, dst)
    assert cac_ban.giu(dst, dst) is None, "chạy lại giao cùng tệp không được giữ trùng"
    assert cac_ban.tro_tin_cu(v, dst) == 1 and v["tin"][0]["tep"] == g and v["tin"][0]["tep_goc"] == dst, "thẻ cũ phải trỏ sang bản đã giữ"
    v["tin"].append({"vai": "video", "tep": dst, "luc": time.time()})
    assert cac_ban.tro_tin_cu(v, dst) == 0 and v["tin"][1]["tep"] == dst, "thẻ của bản hiện tại không được trỏ nhầm sang bản cũ"
    assert cac_ban.la_ban_giu(g) and not cac_ban.la_ban_giu(dst)
    for i in range(9):
        open(dst, "w").write("x" * (i + 20)); t = time.time() - 90 + i * 5; os.utime(dst, (t, t)); cac_ban.giu(dst)
    assert len(cac_ban.ds(dst)) == cac_ban.GIU_TOI_DA, "chỉ giữ số bản tối đa"
    print("ĐẠT")
finally:
    shutil.rmtree(d, ignore_errors=True)
