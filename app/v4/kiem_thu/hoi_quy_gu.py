"""1.3.0 — HỒI QUY GU trước phát hành (kế hoạch mục 7.2): bản mới có làm lệch hình của các video ĐÃ GIAO không (font, màu, vị trí, cỡ chữ)?

Với mỗi dự án đã giao (có dung/thanh-pham.mp4 + ke-hoach.json): lấy N giây có lớp chữ, so
  (a) khung trong thành phẩm đã giao (bản cũ dựng)  với
  (b) khung engine HIỆN TẠI vẽ lại từ ke-hoach.json của chính dự án đó (v4/xem/khung.py — cùng đường với trình chỉnh sửa).
Chỉ so VÙNG LỚP CHỮ/ĐỒ HOẠ (hộp lớp), không so nền video (proxy khác bản gốc). Lệch trung bình vùng lớp > ngưỡng → HỎNG.

Chạy: python hoi_quy_gu.py <thư mục chứa dự án> [số dự án=10] [ngưỡng=18]
Ra: bảng từng dự án + ảnh so sánh dự án lệch nhất (scratch: <thư mục dự án>/dung/hoi-quy-gu.jpg). Mã thoát 1 nếu có dự án HỎNG.
"""
import glob, json, os, subprocess, sys
import numpy as np, cv2

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "xem"))
import khung as K  # noqa: E402

RONG = 540


def khung_tp(video, t):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", "-vf", f"scale={RONG}:-2", "-f", "image2pipe",
                        "-vcodec", "png", "-"], capture_output=True, stdin=subprocess.DEVNULL)
    return cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR) if r.stdout else None


def mot_du_an(d, n_moc=6):
    kh = json.load(open(os.path.join(d, "ke-hoach.json"), encoding="utf-8"))
    lop = [l for l in kh.get("lop") or [] if l.get("kieu") in ("chu", "khoi", "the") and not l.get("sau_nguoi")]
    if not lop:
        return None
    moc = sorted({round((float(l["t0"]) + float(l["t1"])) / 2, 2) for l in lop})
    moc = moc[:: max(1, len(moc) // n_moc)][:n_moc]
    tp = os.path.join(d, "dung", "thanh-pham.mp4")
    lech, mau = [], None
    for t in moc:
        jpg, m = K.khung(d, t, rong=RONG)
        b = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
        a = khung_tp(tp, t)
        if a is None or b is None:
            continue
        if a.shape != b.shape:
            a = cv2.resize(a, (b.shape[1], b.shape[0]))
        H, W = b.shape[:2]
        mask = np.zeros((H, W), bool)
        for h in m.get("hop") or []:
            if h.get("phu_de") or h.get("kieu") not in ("chu", "khoi", "the"):
                continue
            x0, y0, x1, y1 = h["khoi"]
            mask[max(0, int(y0 * H)):int(y1 * H), max(0, int(x0 * W)):int(x1 * W)] = True
        if mask.sum() < 50:
            continue
        # 1.4.2 (L07-18): chỉ so điểm CHỮ (khác hẳn màu nền trong hộp của bản vẽ), không so nền — trình vẽ thiếu proxy cho nền xám
        # phẳng → trước báo HỎNG giả. Hộp mà bản vẽ không có điểm chữ nào thì bỏ (không đủ dữ liệu).
        bb = b.astype(int)
        nen = np.median(bb[mask], axis=0)
        chu = mask & (np.abs(bb - nen).max(axis=2) > 40)
        if chu.sum() < 30:
            continue
        diff = np.abs(a.astype(int) - bb).max(axis=2)
        lech.append(float(diff[chu].mean()))
        if mau is None or lech[-1] == max(lech):
            mau = np.hstack([a, b])
    K.quen(d)
    return (float(np.mean(lech)) if lech else None, len(lech), mau)


def main():
    goc = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 10; nguong = float(sys.argv[3]) if len(sys.argv) > 3 else 18
    ds = sorted([d for d in glob.glob(os.path.join(goc, "*")) if os.path.isfile(os.path.join(d, "dung", "thanh-pham.mp4"))
                 and os.path.isfile(os.path.join(d, "ke-hoach.json"))], key=os.path.getmtime)[-n:]
    hong = 0
    for d in ds:
        try:
            kq = mot_du_an(d)
        except Exception as e:
            print(f"LỖI  {os.path.basename(d)[:48]}: {type(e).__name__}: {e}"[:200]); hong += 1; continue
        if not kq or kq[0] is None:
            print(f"BỎ   {os.path.basename(d)[:48]} (không có lớp chữ để so)"); continue
        tb, so, mau = kq
        ok = tb <= nguong
        hong += not ok
        print(f"{'ĐẠT ' if ok else 'HỎNG'} {os.path.basename(d)[:48]}  lệch vùng chữ TB {tb:5.1f}/255 trên {so} mốc")
        if mau is not None and not ok:
            cv2.imwrite(os.path.join(d, "dung", "hoi-quy-gu.jpg"), mau)
    print(f"{'ĐẠT' if not hong else 'HỎNG'}: {len(ds) - hong}/{len(ds)} dự án")
    sys.exit(1 if hong else 0)


if __name__ == "__main__":
    main()
