"""1.3.0 — phép thử lõi tệp dự án (du_an.py): áp thao tác, tất-cả-hoặc-không, hoàn tác, tách đoạn, ai sửa gì. Chạy: python thu_du_an.py"""
import json, os, shutil, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "du_an"))
import du_an as DA
sys.stdout.reconfigure(encoding="utf-8")

dat = hong = 0


def kiem(ten, dk):
    global dat, hong
    if dk:
        dat += 1
    else:
        hong += 1
        print("  HỎNG:", ten)


tm = tempfile.mkdtemp(prefix="thu-du-an-")
try:
    d = DA.moi("thu", kenh="kenh-thu")
    d["nguon"].append({"id": "n1", "duong": "C:/x.mp4", "vai": "chinh", "thoi_luong": 60})
    DA.ghi(tm, d)
    # 1. thêm rãnh + đoạn (AI)
    d1, so1 = DA.thuc_hien(tm, [
        {"op": "them_ranh", "ranh": {"id": "r_v", "loai": "video"}},
        {"op": "them_doan", "ranh": "r_v", "doan": {"id": "v1", "nguon": "n1", "vao": 0.0, "t": 0.0, "dai": 20.0}},
        {"op": "them_ranh", "ranh": {"id": "r_c", "loai": "chu"}},
        {"op": "them_doan", "ranh": "r_c", "doan": {"id": "c1", "t": 0.3, "dai": 2.4, "noi_dung": {"chu": "TRỞ VỀ"},
                                                    "kieu": {"font": "Be Vietnam Pro", "co": 120, "mau": "#FFCC00"}}},
    ], boi="ai")
    kiem("thêm 2 rãnh", len(d1["ranh"]) == 2 and so1 == 1)
    # 2. người sửa tay font + màu
    d2, _ = DA.thuc_hien(tm, [{"op": "sua_doan", "id": "c1", "dat": {"kieu.font": "Montserrat", "kieu.mau": "#FFFFFF"}}], boi="nguoi")
    kiem("người sửa font", DA.tim_doan(d2, "c1")[2]["kieu"]["font"] == "Montserrat")
    kiem("ai_sua_gi thấy sửa tay", ("c1", "kieu.font") in DA.ai_sua_gi(tm, "nguoi"))
    # 3. tất cả hoặc không: lô có thao tác hỏng → không đổi gì
    truoc = json.dumps(DA.doc(tm), sort_keys=True)
    try:
        DA.thuc_hien(tm, [{"op": "sua_doan", "id": "c1", "dat": {"kieu.co": 200}}, {"op": "xoa_doan", "id": "khong-co"}])
        kiem("lô hỏng phải báo lỗi", False)
    except DA.LoiKhuon as e:
        kiem("lỗi nêu đúng thao tác #2", "#2" in str(e))
    kiem("lô hỏng không đổi tệp", json.dumps(DA.doc(tm), sort_keys=True) == truoc)
    # 4. tách đoạn video rồi hoàn tác
    d4, _ = DA.thuc_hien(tm, [{"op": "tach_doan", "id": "v1", "t": 8.0, "id_moi": "v2"}], boi="nguoi")
    v1, v2 = DA.tim_doan(d4, "v1")[2], DA.tim_doan(d4, "v2")[2]
    kiem("tách: dai", v1["dai"] == 8.0 and v2["dai"] == 12.0 and v2["t"] == 8.0)
    kiem("tách: điểm vào nguồn dời theo", v2["vao"] == 8.0)
    d5, lo = DA.hoan_tac(tm)
    kiem("hoàn tác tách", lo == 3 and len(DA.tim_ranh(d5, "r_v")[1]["doan"]) == 1 and DA.tim_doan(d5, "v1")[2]["dai"] == 20.0)
    # 5. hoàn tác tiếp → bỏ sửa tay font
    d6, lo = DA.hoan_tac(tm)
    kiem("hoàn tác sửa font", lo == 2 and DA.tim_doan(d6, "c1")[2]["kieu"]["font"] == "Be Vietnam Pro" and DA.tim_doan(d6, "c1")[2]["kieu"]["mau"] == "#FFCC00")
    # 6. dat cấp dự án, không cho đặt ranh/schema
    d7, _ = DA.thuc_hien(tm, [{"op": "dat", "dat": {"y_do": "video dạy quay", "camera": [{"t": 0, "z": 1.0}]}}])
    kiem("dat y_do", d7["y_do"] == "video dạy quay")
    try:
        DA.thuc_hien(tm, [{"op": "dat", "dat": {"schema": 9}}]); kiem("chặn đặt schema", False)
    except DA.LoiKhuon:
        kiem("chặn đặt schema", True)
    # 7. kiểu dữ liệu sai
    try:
        DA.thuc_hien(tm, [{"op": "sua_doan", "id": "c1", "dat": {"dai": -1}}]); kiem("chặn dai âm", False)
    except DA.LoiKhuon:
        kiem("chặn dai âm", True)
    # 8. lược đồ mới hơn app
    dd = DA.doc(tm); dd["schema"] = 99; DA.ghi(tm, dd)
    try:
        DA.doc(tm); kiem("chặn lược đồ mới hơn", False)
    except DA.LoiKhuon:
        kiem("chặn lược đồ mới hơn", True)
finally:
    shutil.rmtree(tm, ignore_errors=True)
print(f"ĐẠT {dat}/{dat + hong}")
sys.exit(1 if hong else 0)
