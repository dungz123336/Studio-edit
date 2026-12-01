"""1.3.0 phép thử 5 (phần cấu trúc): di trú dự án v3 thật → du-an.json → công thức v3; so với công thức gốc (lớp, âm, trường) + cat thật.
Chạy: python thu_di_tru.py <thư mục chứa dự án> [số dự án]"""
import glob, json, os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "du_an"))
import cau_v3 as C, du_an as DA

def _so(x):
    if isinstance(x, bool) or x is None:
        return x
    if isinstance(x, (int, float)):
        return round(float(x), 3)
    if isinstance(x, dict):
        return {k: _so(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_so(v) for v in x]
    return x


def chuan(x):
    return json.dumps(_so(x), ensure_ascii=False, sort_keys=True)

goc = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
ds = sorted([d for d in glob.glob(os.path.join(goc, "*")) if os.path.isfile(os.path.join(d, "cong-thuc.json")) and os.path.isfile(os.path.join(d, "ke-hoach.json"))],
            key=os.path.getmtime)[-n:]
dat = 0
for d in ds:
    ct = json.load(open(os.path.join(d, "cong-thuc.json"), encoding="utf-8"))
    kh = json.load(open(os.path.join(d, "ke-hoach.json"), encoding="utf-8"))
    da = C.tu_thu_muc(d)
    DA.ap_dung(da, [])                                     # khuôn hợp lệ với lõi
    ve = C.sang_cong_thuc(json.loads(json.dumps(da)))
    loi = []
    for k in set(ct) | set(ve):
        if k in ("cat",):
            continue
        if k == "lop":
            a = {l["id"]: l for l in ct.get("lop") or []}; b = {l["id"]: l for l in ve.get("lop") or []}
            if set(a) != set(b): loi.append(f"lop id khác {set(a) ^ set(b)}")
            for i in a:
                if i in b and chuan(a[i]) != chuan(b[i]):
                    la, lb = json.loads(chuan(a[i])), json.loads(chuan(b[i]))
                    if abs(float(la["t0"]) - float(lb["t0"])) > 1e-3 or abs(float(la["t1"]) - float(lb["t1"])) > 1e-3:
                        loi.append(f"lớp {i}: thời gian khác")
                    la.pop("t0"); la.pop("t1"); lb.pop("t0"); lb.pop("t1")
                    if chuan(la) != chuan(lb): loi.append(f"lớp {i}: trường khác")
            if [l["id"] for l in ct.get("lop") or []] != [l["id"] for l in ve.get("lop") or []]: loi.append("thứ tự lớp khác")
        elif k == "am":
            a, b = ct.get("am") or {}, ve.get("am") or {}
            for kk in set(a) | set(b):
                if chuan(a.get(kk)) != chuan(b.get(kk)):
                    loi.append(f"am.{kk} khác: {chuan(a.get(kk))[:120]} | {chuan(b.get(kk))[:120]}")
        elif chuan(ct.get(k)) != chuan(ve.get(k)):
            loi.append(f"{k} khác")
    cat_goc = ct.get("cat") or kh.get("cat")
    if [(c["src"], round(c["a"], 3), round(c["b"], 3)) for c in cat_goc] != [(c["src"], round(c["a"], 3), round(c["b"], 3)) for c in ve.get("cat") or []]:
        loi.append("cat khác")
    so_doan = sum(len(r["doan"]) for r in da["ranh"])
    print(("ĐẠT " if not loi else "HỎNG ") + os.path.basename(d)[:48], f"{len(da['ranh'])} rãnh / {so_doan} đoạn", "; ".join(loi)[:400])
    dat += not loi
print(f"ĐẠT {dat}/{len(ds)}")
