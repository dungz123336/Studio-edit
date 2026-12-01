"""1.4.1 — tìm lại video khi thư mục giao bị đổi tên / dời chỗ (studio/dien_hoa.tim_lai_video): thẻ chính, bản giữ trong cac-ban/,
tep_goc, bìa đều sang thư mục mới; thư mục gốc vắng (rút ổ ngoài) thì không trỏ sang chỗ khác. Chạy trên thư mục tạm."""
import sys as _sys_u8  # 1.4.2 (L07-17): console cp1252 → in tiếng Việt / ✓ không nổ UnicodeEncodeError
for _l in (_sys_u8.stdout, _sys_u8.stderr):
    try:
        _l.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import os, sys, json, tempfile, shutil
T = tempfile.mkdtemp(prefix="thu-tim-lai-")
os.environ["STUDIO_DATA"] = os.path.join(T, "data")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "studio"))
import du_lieu as D, dien_hoa, don_rac
goc = os.path.join(T, "giao"); proj = os.path.join(T, "du-an", "p1")
os.makedirs(proj); g = os.path.join(goc, "lam-lai"); os.makedirs(os.path.join(g, "cac-ban"))
for f in ("lam-lai.mp4", "bia-lam-lai.png", os.path.join("cac-ban", "lam-lai-20261127-100000.mp4")):
    open(os.path.join(g, f), "wb").write(b"x")
open(os.path.join(g, ".du-an"), "w", encoding="utf-8").write(proj)
don_rac.thu_muc_giao = lambda: [goc]
dien_hoa._du_an_cua = lambda vid: [proj]
vid = "20261127-120000-test"
os.makedirs(os.path.join(D.DATA, "viec"), exist_ok=True)
viec = {"id": vid, "ten": "thu", "tin": [
  {"vai": "video", "tep": os.path.join(g, "cac-ban", "lam-lai-20261127-100000.mp4"), "tep_goc": os.path.join(g, "lam-lai.mp4"), "bia": os.path.join(g, "bia-lam-lai.png"), "thu_muc": g, "luc": 1},
  {"vai": "video", "tep": os.path.join(g, "lam-lai.mp4"), "bia": os.path.join(g, "bia-lam-lai.png"), "thu_muc": g, "luc": 2}]}
json.dump(viec, open(os.path.join(D.DATA, "viec", vid + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
ok = True
def kiem(ten, dk):
    global ok; ok &= bool(dk); print(("  OK  " if dk else "  HỎNG ") + ten)
# 3. còn tệp → giữ nguyên
v = dien_hoa.tim_lai_video(vid, D.doc_viec(vid))
kiem("còn tệp: không đổi gì", v["tin"][1]["tep"] == os.path.join(g, "lam-lai.mp4"))
# 1. đổi tên thư mục giao
g2 = g + "-"; os.rename(g, g2); dien_hoa._BAN_DO["luc"] = 0; dien_hoa._KHONG_THAY.clear()
v = dien_hoa.tim_lai_video(vid, D.doc_viec(vid)); a, b = v["tin"]
kiem("thẻ chính → thư mục mới", b["tep"] == os.path.join(g2, "lam-lai.mp4") and b["thu_muc"] == g2 and b["bia"] == os.path.join(g2, "bia-lam-lai.png"))
kiem("bản giữ trong cac-ban → thư mục mới", a["tep"] == os.path.join(g2, "cac-ban", "lam-lai-20261127-100000.mp4"))
kiem("tep_goc của bản giữ → thư mục mới", a["tep_goc"] == os.path.join(g2, "lam-lai.mp4"))
kiem("đã ghi vào tệp việc", D.doc_viec(vid)["tin"][0]["tep"] == a["tep"])
# 2. ổ gốc vắng (rút ổ) → không đổi. 1.4.2 (B5): chỉ chặn khi CẢ Ổ vắng (dời thư mục trong cùng ổ thì phải tìm lại được — F:\EditVideo\KQ)
#    → giả lập bằng một ký tự ổ không có trên máy (trước giả bằng thư mục vắng: nay đó là ca «dời chỗ», tìm lại là đúng)
O_VANG = next((c + ":\\" for c in "QRSTUVWXYZ" if not os.path.exists(c + ":\\")), None) if os.name == "nt" else "/khong-co-o-nay/"
viec["tin"][1]["tep"] = os.path.join(O_VANG, "o-rut", "lam-lai", "lam-lai.mp4")
json.dump(viec, open(os.path.join(D.DATA, "viec", vid + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
dien_hoa._KHONG_THAY.clear(); dien_hoa._BAN_DO["luc"] = 0
v = dien_hoa.tim_lai_video(vid, D.doc_viec(vid))
kiem("ổ gốc vắng: không trỏ sang chỗ khác", v["tin"][1]["tep"] == os.path.join(O_VANG, "o-rut", "lam-lai", "lam-lai.mp4"))
shutil.rmtree(T, ignore_errors=True)
print("ĐẠT" if ok else "HỎNG")