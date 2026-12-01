"""1.3.0 — KIỂM THỬ bộ não hồ sơ (v4/nao/bo_nao.py). Chạy: python thu_bo_nao.py [--lon]
--lon: thêm phép thử 10.000 sự kiện + 4 tiến trình ghi song song (đo thời gian nạp).
Mã thoát 1 nếu có phép thử hỏng. Mọi dữ liệu nằm trong thư mục tạm (STUDIO_CA_NHAN), không đụng hồ sơ thật.
"""
import json, os, shutil, subprocess, sys, tempfile, threading, time

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
TAM = os.environ.get("THU_BO_NAO_TAM") or tempfile.mkdtemp(prefix="thu-bo-nao-")     # tiến trình con dùng chung thư mục của tiến trình cha
os.environ["STUDIO_CA_NHAN"] = TAM
sys.path.insert(0, os.path.join(HERE, "..", "nao"))
import bo_nao as B  # noqa: E402

HONG = []


def kiem(ten, dk, them=""):
    print(("  ĐẠT  " if dk else "  HỎNG ") + ten + (f" — {them}" if them and not dk else ""))
    if not dk:
        HONG.append(ten)


def nem(fn):
    try:
        fn()
    except B.LoiBoNao as e:
        return str(e)
    return None


def con():
    """tiến trình con: ghi 50 sự kiện + 5 thẻ vào hồ sơ `song-song` (dùng cho phép thử nhiều tiến trình)"""
    for i in range(50):
        B.ghi_su_kien("song-song", "tin_khach", f"tin {os.getpid()}-{i}", viec=f"v{os.getpid()}")
    for i in range(5):
        B.ghi_the("song-song", {"dieu": f"điều {os.getpid()}-{i}", "nguon": "ai_quan_sat"})


def main():
    hs = "kenh-thu"
    print("1. Sổ sự kiện")
    a = B.ghi_su_kien(hs, "tin_khach", "Chữ to hơn nữa, lần sau đừng dùng màu đỏ", viec="v1", khoa_trung="v1:1")
    b = B.ghi_su_kien(hs, "tin_khach", "trùng", viec="v1", khoa_trung="v1:1")
    kiem("khoá chống trùng trả sự kiện cũ", b.get("trung") and b["id"] == a["id"])
    kiem("tin khách vào hàng chờ xử lý", [s["id"] for s in B.cho_xu_ly(hs)] == [a["id"]])
    kiem("loại sự kiện lạ bị từ chối", nem(lambda: B.ghi_su_kien(hs, "la", "x")) is not None)
    kiem("mã hồ sơ lạ bị từ chối", nem(lambda: B.ghi_su_kien("../x", "tin_khach", "x")) is not None)
    pb0 = B.phien_ban(hs)

    print("2. Thẻ nhớ")
    kiem("thẻ khách nói thiếu nguyên văn bị từ chối", nem(lambda: B.ghi_the(hs, {"dieu": "chữ to", "nguon": "khach_noi"})) is not None)
    t1 = B.ghi_the(hs, {"dieu": "Chữ trên hình to hơn mức đang dùng", "nguyen_van": "Chữ to hơn nữa", "nguon": "khach_noi", "chu_de": "chu",
                        "su_kien": [a["id"]]})
    B.danh_dau_xu_ly(hs, a["id"], "the", the=t1["id"])
    kiem("phân loại xong thì hết chờ", B.cho_xu_ly(hs) == [])
    kiem("phiên bản bộ não tăng", B.phien_ban(hs) > pb0)
    t2 = B.ghi_the(hs, {"dieu": "Kênh ít dùng B-roll", "nguon": "ai_quan_sat", "chu_de": "broll"})
    loi = nem(lambda: B.ghi_the(hs, {"dieu": "Chữ nhỏ là đủ", "nguon": "ai_quan_sat", "chu_de": "chu"}, thay=[t1["id"]]))
    kiem("AI nhận xét không thay được lời khách", loi is not None, str(loi))
    t3 = B.ghi_the(hs, {"dieu": "Chữ vừa phải, nhỏ hơn bản 25/11", "nguyen_van": "chữ nhỏ lại chút", "nguon": "khach_noi", "chu_de": "chu"}, thay=[t1["id"]])
    hl = {t["id"] for t in B.doc_the(hs)}
    kiem("thẻ mới thay thẻ cũ, thẻ cũ không còn hiệu lực", t3["id"] in hl and t1["id"] not in hl)
    cu = next(t for t in B.doc_the(hs, ca_cu=True) if t["id"] == t1["id"])
    kiem("thẻ cũ vẫn tra lại được, trỏ tới thẻ thay", cu["trang_thai"] == "da_thay" and cu["thay_boi"] == t3["id"])
    vb = open(os.path.join(TAM, hs, "BAN-SAC.md"), encoding="utf-8").read()
    kiem("bản hiện hành in thẻ thắng, không in thẻ đã thay", "chữ nhỏ lại chút" in vb and "Chữ to hơn nữa" not in vb)
    kiem("thẻ AI nhận xét in riêng, ghi rõ không ràng buộc", vb.index("CHƯA AI XÁC NHẬN") < vb.index("Kênh ít dùng B-roll"))
    B.sua_the(hs, t2["id"], xac_nhan=True)
    kiem("khách xác nhận thẻ AI → thành lời khách", next(t for t in B.doc_the(hs) if t["id"] == t2["id"])["nguon"] == "khach_noi")
    B.sua_the(hs, t2["id"], trang_thai="da_go")
    kiem("gỡ thẻ: hết hiệu lực nhưng còn trong tệp", t2["id"] not in {t["id"] for t in B.doc_the(hs)}
         and t2["id"] in {t["id"] for t in B.doc_the(hs, ca_cu=True)})
    kiem("có bản sao lưu thẻ nhớ", len(os.listdir(os.path.join(B.thu_muc(hs), "sao-luu"))) >= 3)

    print("3. Thẻ video, từ riêng, khối nạp")
    B.ghi_the_video(hs, "20261125-1139-lam-lai-0118", luc_giao=time.time(), dai=70.7, da_dung={"so_bia": 3, "b_roll": 4},
                    yeu_cau=[{"nguyen_van": "B-roll động", "trang_thai": "dat", "chung": "giây 8,4"}], nghiem_thu={"dat": 1, "chua": 0})
    B.ghi_the_video(hs, "20261125-1139-lam-lai-0118", chua_ung=True,
                    them_gop_y={"su_kien": "sk-x", "ngay": "2026-11-25", "noi_dung": "anh không yêu cầu tách người"})
    B.ghi_the_video(hs, "20261125-1139-lam-lai-0118", them_gop_y={"su_kien": "sk-x", "ngay": "2026-11-25", "noi_dung": "lặp"})
    v = B.doc_the_video(hs, "20261125-1139-lam-lai-0118")
    kiem("thẻ video trộn trường, góp ý không trùng", v["dai"] == 70.7 and v["chua_ung"] and len(v["gop_y"]) == 1)
    B.ghi_tu_rieng(hs, "CapCut", ["Cắp cắt", "cap cut"])
    B.ghi_tu_rieng(hs, "capcut", ["Cắp cắt", "kép cắt"])
    kiem("từ riêng gộp cách nghe nhầm", B.doc_tu_dien(hs)[0]["nghe_nham"] == ["Cắp cắt", "cap cut", "kép cắt"])
    c = B.ghi_su_kien(hs, "tin_khach", "Video này bỏ nhạc đi", viec="v2")
    kn = B.khoi_nap(hs, viec="v2")          # 1.4.2 (B4): khối chỉ đưa tin chờ của ĐÚNG việc đang làm
    kiem("khối nạp có thẻ, từ riêng, video chưa ưng, tin chưa phân loại",
         all(x in kn for x in ("chữ nhỏ lại chút", "CapCut", "KHÁCH CHƯA ƯNG", "anh không yêu cầu tách người", "Video này bỏ nhạc đi", c["id"])))
    kiem("bộ não đổi → có khối cập nhật; không đổi → rỗng", B.khoi_cap_nhat(hs, 0) != "" and B.khoi_cap_nhat(hs, B.phien_ban(hs)) == "")

    print("4. Tra cứu chia trang")
    for i in range(65):
        B.ghi_the(hs, {"dieu": f"điều số {i}", "nguon": "ai_quan_sat", "chu_de": "khac"})
    r = B.tim(hs, loai="the", moi_trang=30)
    kiem("chia trang báo đủ tổng và số trang", r["tong"] == 68 and r["so_trang"] == 3 and len(r["muc"]) == 30)
    kiem("trang cuối là phần còn lại", len(B.tim(hs, loai="the", moi_trang=30, trang=3)["muc"]) == 8)
    kiem("lọc theo từ", B.tim(hs, tu="điều số 64")["tong"] == 1)
    kiem("tra sổ sự kiện gốc", B.tim(hs, tu="màu đỏ", loai="su_kien")["tong"] == 1)

    print("5. Hỏng tệp, dựng lại, xuất / nhập")
    open(os.path.join(B.thu_muc(hs), "trang-thai.json"), "w", encoding="utf-8").write("{hỏng")
    os.remove(os.path.join(B.thu_muc(hs), "trang-thai.json.bak")) if os.path.isfile(os.path.join(B.thu_muc(hs), "trang-thai.json.bak")) else None
    kiem("trạng thái hỏng → dựng lại từ sổ sự kiện, vẫn biết tin chưa xử lý", [s["id"] for s in B.cho_xu_ly(hs)] == [c["id"]])
    p = os.path.join(B.thu_muc(hs), "tri-nho.json")
    lanh = json.load(open(p, encoding="utf-8"))
    open(p, "w", encoding="utf-8").write("{\"the\": [")
    kiem("thẻ nhớ hỏng → đọc bản .bak", len(B.doc_the(hs, ca_cu=True)) >= len(lanh["the"]) - 1)
    json.dump(lanh, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    z = B.xuat(hs, os.path.join(TAM, "xuat.zip"))
    kq = B.nhap("kenh-moi", z)
    kiem("nhập sang hồ sơ mới: đủ thẻ, đủ tin chưa xử lý, có thẻ video", kq["the"] == len(lanh["the"])
         and [s["id"] for s in B.cho_xu_ly("kenh-moi")] == [c["id"]] and B.doc_the_video("kenh-moi", "20261125-1139-lam-lai-0118"))
    n1 = sum(1 for _ in B.doc_su_kien("kenh-moi"))
    B.nhap("kenh-moi", z)
    kiem("nhập lại không nhân đôi sự kiện, không nhân đôi thẻ", sum(1 for _ in B.doc_su_kien("kenh-moi")) == n1 + 1
         and len(B.doc_the("kenh-moi", ca_cu=True)) == len(lanh["the"]))

    print("6. Nhiều luồng cùng ghi")
    ds = [threading.Thread(target=lambda i=i: [B.ghi_su_kien("luong", "tin_khach", f"{i}-{j}") for j in range(40)]) for i in range(6)]
    [t.start() for t in ds]
    [t.join() for t in ds]
    kiem("6 luồng × 40 sự kiện: không mất dòng nào", sum(1 for _ in B.doc_su_kien("luong")) == 240 and len(B.cho_xu_ly("luong")) == 240)

    if "--lon" in sys.argv:
        print("7. Nhiều tiến trình + 10.000 sự kiện")
        ps = [subprocess.Popen([sys.executable, os.path.abspath(__file__), "--con"], env=dict(os.environ, THU_BO_NAO_TAM=TAM)) for _ in range(4)]
        [q.wait() for q in ps]
        kiem("4 tiến trình: đủ 200 sự kiện tin khách", sum(1 for _ in B.doc_su_kien("song-song", loai="tin_khach")) == 200)
        the = B.doc_the("song-song")
        kiem("4 tiến trình: đủ 20 thẻ, mã không trùng", len(the) == 20 and len({t["id"] for t in the}) == 20)
        t0 = time.time()
        for lo in range(0, 10000, 500):                 # bơm theo lô dưới khoá (như bước di trú); đo riêng giá của MỘT sự kiện lẻ ở dưới
            with B.khoa("lon", toi_da=120):
                for i in range(lo, lo + 500):
                    sk = B.ghi_su_kien("lon", "tin_khach", f"tin số {i}: " + "chữ " * 20, viec=f"v{i % 300}", khoa_trung=f"v{i % 300}:{i}")
                    if i % 10:
                        B.danh_dau_xu_ly("lon", sk["id"], "khong_gop_y")
        t_ghi = time.time() - t0
        with B.khoa("lon", toi_da=120):
            for i in range(300):
                B.ghi_the("lon", {"dieu": f"điều {i} " + "nội dung " * 10, "nguyen_van": f"lời {i}", "nguon": "khach_noi", "chu_de": B.CHU_DE[i % 14]})
        for i in range(400):
            B.ghi_the_video("lon", f"video-{i:04d}", luc_giao=time.time() - i * 3600, da_dung={"so_bia": 3})
        t0 = time.time()
        for i in range(20):
            B.ghi_su_kien("lon", "giao", f"lẻ {i}")
        t_le = (time.time() - t0) / 20
        kiem("bộ não 10.000 sự kiện: ghi MỘT sự kiện lẻ dưới 0,5 giây", t_le < 0.5, f"{t_le:.2f} s")
        B.khoi_nap("lon")                                 # lần đầu dựng chỉ mục thẻ video
        t0 = time.time()
        kn = B.khoi_nap("lon")
        t_nap = time.time() - t0
        print(f"     ghi 10.000 sự kiện + 9.000 lần phân loại: {t_ghi:.1f} s · một sự kiện lẻ {t_le * 1000:.0f} ms · nạp: {t_nap:.2f} s · khối nạp {len(kn):,} ký tự · chờ xử lý {len(B.cho_xu_ly('lon'))}")
        kiem("10.000 sự kiện: đủ 300 thẻ khách trong khối nạp (không cắt)", all(f"[t{i:04d}]" in kn for i in (1, 150, 300)))
        kiem("10.000 sự kiện: 1.000 tin chưa phân loại đều có trong khối nạp", kn.count("«tin số") == 1000)
        kiem("10.000 sự kiện: nạp dưới 5 giây", t_nap < 5, f"{t_nap:.1f} s")
        kiem("video cũ được báo số lượng, không vứt âm thầm", "còn 390 video cũ hơn" in kn)
    print("\nKẾT QUẢ:", "TẤT CẢ ĐẠT" if not HONG else f"{len(HONG)} HỎNG: {HONG}")
    shutil.rmtree(TAM, ignore_errors=True)
    sys.exit(1 if HONG else 0)


if __name__ == "__main__":
    if "--con" in sys.argv:
        con()
    else:
        main()
