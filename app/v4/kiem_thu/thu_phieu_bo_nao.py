"""1.3.0 — KIỂM THỬ công cụ AI mới (bộ não + phiếu yêu cầu + nghiệm thu + cổng giao) trên BẢN SAO một dự án thật. Không gọi AI, không dựng.
Chạy: python thu_phieu_bo_nao.py <thư mục dự án thật đã giao>   (mã thoát 1 nếu có mục hỏng)
"""
import json, os, shutil, sys, tempfile

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
GOC = sys.argv[1]
TAM = tempfile.mkdtemp(prefix="thu-phieu-")
DA_DIR = os.path.join(TAM, "du-an", os.path.basename(GOC.rstrip("\\/")))
os.makedirs(os.path.join(DA_DIR, "doc"))
for t in ("du-an.json", "phieu.json", "thao-tac.jsonl"):
    if os.path.isfile(os.path.join(GOC, t)):
        shutil.copy2(os.path.join(GOC, t), DA_DIR)
shutil.copy2(os.path.join(GOC, "doc", "loi.json"), os.path.join(DA_DIR, "doc"))
CT = os.path.join(TAM, "con-tro")
open(CT, "w", encoding="utf-8").write(DA_DIR)
os.environ.update(STUDIO_CA_NHAN=os.path.join(TAM, "ca-nhan"), STUDIO_DATA=os.path.join(TAM, "data"), HO_SO="kenh-thu",
                  STUDIO_VIEC="viec-a", QUY_TRINH_PHIEU2=CT, STUDIO_DU_AN=os.path.join(TAM, "du-an"))
os.makedirs(os.environ["STUDIO_DATA"])
sys.path.insert(0, os.path.join(APP, "v4", "ai"))
import may_chu_mcp as M  # noqa: E402

BN, YC = M.BN, M.YC
HONG = []


def kiem(ten, dk, them=""):
    print(("  ĐẠT  " if dk else "  HỎNG ") + ten + (f" — {them}" if them and not dk else ""))
    if not dk:
        HONG.append(ten)


def chu(kq):
    return " ".join(x.get("text", "") for x in kq if x.get("type") == "text")


def loi(fn, a):
    try:
        return chu(fn(a)), False
    except M.LoiCongCu as e:
        return str(e), True


sk_a = BN.ghi_su_kien("kenh-thu", "tin_khach", "Làm 3 bìa, không tách người, chữ to hơn", viec="viec-a")["id"]
sk_b = BN.ghi_su_kien("kenh-thu", "tin_khach", "video kia bỏ nhạc", viec="viec-b")["id"]

print("1. Cổng dựng khi chưa có phiếu")
kiem("`dung` từ chối khi chưa có phiếu", "chưa có PHIẾU YÊU CẦU" in chu(M.ct_dung({})))
kiem("`giao` từ chối khi chưa có phiếu", "CHƯA GIAO" in chu(M.ct_giao({})))

print("2. Phiếu yêu cầu")
t, e = loi(M.ct_yeu_cau_ghi, {"muc": [{"nguon": "tin", "hieu_la": "3 bìa"}]})
kiem("mục nguồn tin thiếu nguyên văn bị từ chối", e and "nguyen_van" in t)
t, e = loi(M.ct_yeu_cau_ghi, {"muc": [
    {"nguon": "tin", "nguyen_van": "Làm 3 bìa", "hieu_la": "giao 3 phương án bìa", "kiem_may": {"loai": "so_bia", "muon": 3}},
    {"nguon": "tin", "nguyen_van": "không tách người", "hieu_la": "không lớp sau người, không nền thay", "kiem_may": {"loai": "tach_nguoi", "muon": False}},
    {"nguon": "tin", "nguyen_van": "chữ to hơn", "hieu_la": "chữ trên hình to hơn bản trước"}],
    "mo_ho": [{"cau": "to hơn bao nhiêu", "gia_dinh": "to hơn rõ rệt nhìn trên điện thoại"}]})
kiem("lập phiếu 3 mục", not e and YC.dem(DA_DIR)["tong"] == 3, t[:200])

print("3. Nghiệm thu + cổng giao")
t, e = loi(M.ct_nghiem_thu, {"ket_qua": [{"id": "y01", "trang_thai": "dat"}]})
kiem("chấm đạt thiếu bằng chứng bị từ chối", e and "chung" in t)
st = YC.su_that(M.DA.doc(DA_DIR))
M.ct_yeu_cau_ghi({"muc": [{"id": "y01", "nguon": "tin", "nguyen_van": "Làm 3 bìa", "hieu_la": "giao 3 phương án bìa",
                           "kiem_may": {"loai": "so_bia", "muon": st["so_bia"] + 1}}]})
t = chu(M.ct_nghiem_thu({"ket_qua": [{"id": "y01", "trang_thai": "dat", "chung": "soi bìa"},
                                     {"id": "y02", "trang_thai": "dat", "chung": "soi giây 5, 10"},
                                     {"id": "y03", "trang_thai": "dat", "chung": "giây 2"}]}))
kiem("máy bắt mục chấm ĐẠT mà số đếm không khớp", "CÒN CHẶN GIAO" in t and "so_bia" in t, t[-300:])
M.ct_yeu_cau_ghi({"muc": [{"id": "y01", "nguon": "tin", "nguyen_van": "Làm 3 bìa", "hieu_la": "giao 3 phương án bìa",
                           "kiem_may": {"loai": "so_bia", "muon": st["so_bia"]}}]})
kiem("sửa nội dung mục → mục phải chấm lại", YC.doc(DA_DIR)["muc"][0].get("trang_thai") is None)
t = chu(M.ct_nghiem_thu({"ket_qua": [{"id": "y01", "trang_thai": "dat", "chung": "soi bìa 1-3"}]}))
ly, _ = YC.kiem_giao(DA_DIR, M.DA.doc(DA_DIR), M._luc_tin_cuoi("kenh-thu"))
kiem("đủ mục, số khớp → không còn lý do chặn (trừ tin mới hơn phiếu)", [x for x in ly if "nhắn thêm" not in x] == [] or st["tach_nguoi"], str(ly))
BN.ghi_su_kien("kenh-thu", "tin_khach", "thêm phụ đề vàng", viec="viec-a")
ly, _ = YC.kiem_giao(DA_DIR, M.DA.doc(DA_DIR), M._luc_tin_cuoi("kenh-thu"))
kiem("khách nhắn thêm sau khi lập phiếu → chặn tới khi cập nhật phiếu", any("nhắn thêm" in x for x in ly))

print("4. Bộ não qua công cụ")
t = chu(M.ct_bo_nao_ghi({"the": [{"dieu": "Không dùng tách người", "nguon": "khach_noi", "su_kien": ["sk-0000000000000-ffff"], "nguyen_van": "x"}]}))
kiem("thẻ khách nói trỏ tới sự kiện không có thật bị từ chối", "SAI KHUÔN" in t)
t = chu(M.ct_bo_nao_ghi({"the": [{"dieu": "Không dùng tách người / xoá nền", "nguon": "khach_noi", "su_kien": [sk_a],
                                  "nguyen_van": "không tách người", "chu_de": "hieu_ung"}],
                         "xu_ly": [{"su_kien": sk_a, "kq": "the", "the": 1}, {"su_kien": sk_b, "kq": "chi_video"}],
                         "tu_rieng": [{"tu": "CapCut", "nghe_nham": ["Cắp cắt"]}]}))
kiem("ghi thẻ + báo một dòng «Em đã nhớ cho kênh»", "Em đã nhớ cho kênh: Không dùng tách người" in t, t)
cho = {s["id"] for s in BN.cho_xu_ly("kenh-thu")}
kiem("tin của chính việc được phân loại, tin việc khác giữ cho thủ thư", sk_a not in cho and sk_b in cho)
kiem("bản hiện hành có thẻ mới", "Không dùng tách người" in open(os.path.join(TAM, "ca-nhan", "kenh-thu", "BAN-SAC.md"), encoding="utf-8").read())
t = chu(M.ct_bo_nao_tim({"tu": "tách người"}))
kiem("tra bộ não theo từ", t.startswith("1 mục"), t[:120])
t = chu(M.ct_bo_nao_doc({}))
kiem("đọc bộ não kèm phiếu yêu cầu của video", "Không dùng tách người" in t and "PHIẾU YÊU CẦU" in t and "CapCut" in t)
kiem("tên công cụ cũ so_kenh_doc vẫn gọi được", "BỘ NÃO KÊNH" in chu(M.BANG["so_kenh_doc"]({})))
kiem("bảng công cụ có đủ 5 công cụ mới", all(n in M.BANG for n in ("bo_nao_doc", "bo_nao_ghi", "bo_nao_tim", "yeu_cau_ghi", "nghiem_thu")))

print("5. Thẻ video lúc giao (máy ghi từ dự án thật)")
M._ghi_the_video(DA_DIR, "kenh-thu")
v = BN.doc_the_video("kenh-thu", os.path.basename(DA_DIR))
kiem("thẻ video có số đếm thật + phiếu + nghiệm thu", v and v["da_dung"]["so_bia"] == st["so_bia"] and v["yeu_cau"] and v["nghiem_thu"]["tong"] == 3)
print("\nKẾT QUẢ:", "TẤT CẢ ĐẠT" if not HONG else f"{len(HONG)} HỎNG: {HONG}")
shutil.rmtree(TAM, ignore_errors=True)
sys.exit(1 if HONG else 0)
