# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.3.0 — TỆP DỰ ÁN = DÒNG THỜI GIAN (một nguồn sự thật cho mỗi video). AI và người dùng sửa bằng CÙNG bộ thao tác.

Tệp trong thư mục dự án:
  du-an.json   — trạng thái hiện tại (lược đồ `LUOC_DO`, có số phiên bản `schema`)
  thao-tac.jsonl — nhật ký thao tác: mỗi dòng {so, luc, boi: "ai"|"nguoi", op, nguoc} — hoàn tác/làm lại, biết ai sửa gì

Nguyên tắc (anh chốt 23/11):
- Không có trường "bỏ trống để máy điền": giá trị lấy từ sổ kênh LÚC TẠO lớp và ghi thẳng vào tệp → đọc tệp là biết hình.
- Máy không chặn thẩm mỹ: thao tác chỉ bị từ chối khi SAI KHUÔN (id không có, kiểu dữ liệu sai). Mọi thứ khác là số đo.
- Không mang gu: tệp này không có giá trị mặc định thẩm mỹ nào.

Thao tác (`op`):
  them_ranh {ranh}                      thêm rãnh (track)
  xoa_ranh  {id}
  them_doan {ranh, doan, vi_tri?}       thêm đoạn (clip/lớp) vào rãnh
  sua_doan  {id, dat: {"a.b.c": giá trị|None}}   đặt (None = bỏ) trường trong đoạn theo đường chấm
  xoa_doan  {id}
  tach_doan {id, t}                     tách đoạn tại giây thành phẩm t → hai đoạn
  dat       {dat: {"a.b": giá trị|None}}  đặt trường cấp dự án (khung, camera, mau, bia, y_do…)
"""
import copy, json, os, threading, time, uuid

SCHEMA = 1
LOAI_RANH = ("video", "chu", "phu_de", "do_hoa", "hinh", "am", "web")
_KHOA = threading.RLock()


class LoiKhuon(ValueError):
    """thao tác sai khuôn — trả nguyên văn cho AI / giao diện, không đoán sửa"""


# ───────────────────────────── tạo / đọc / ghi ─────────────────────────────
def moi(ten, khung=(1080, 1920), fps=30, kenh=None):
    return {"schema": SCHEMA, "id": uuid.uuid4().hex[:12], "ten": ten, "tao_luc": time.time(),
            "khung": {"w": int(khung[0]), "h": int(khung[1]), "fps": float(fps)},
            "kenh": kenh, "nguon": [], "ranh": [], "camera": [], "mau": {}, "bia": [], "y_do": ""}


def _p(thu_muc, ten):
    return os.path.join(thu_muc, ten)


def doc(thu_muc):
    with open(_p(thu_muc, "du-an.json"), encoding="utf-8") as f:
        d = json.load(f)
    return nang_cap(d)


def ghi(thu_muc, d):
    """ghi nguyên tử (tệp tạm + os.replace) — mất điện giữa chừng không làm hỏng tệp"""
    os.makedirs(thu_muc, exist_ok=True)
    tam = _p(thu_muc, f".du-an.{os.getpid()}.{threading.get_ident()}.tam")
    with open(tam, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tam, _p(thu_muc, "du-an.json"))


def nang_cap(d):
    """lược đồ cũ → mới (mỗi bước một hàm, không bao giờ đổi hình của dự án đã có)"""
    v = int(d.get("schema") or 0)
    if v > SCHEMA:
        raise LoiKhuon(f"dự án lược đồ {v} mới hơn bản Studio này ({SCHEMA}) — cập nhật Studio")
    # (chưa có bước nào: SCHEMA = 1 là bản đầu)
    d["schema"] = SCHEMA
    return d


# ───────────────────────────── tra cứu ─────────────────────────────
def tim_ranh(d, rid):
    for i, r in enumerate(d["ranh"]):
        if r.get("id") == rid:
            return i, r
    raise LoiKhuon(f"không có rãnh `{rid}`")


def tim_doan(d, did):
    for r in d["ranh"]:
        for i, x in enumerate(r.get("doan") or []):
            if x.get("id") == did:
                return r, i, x
    raise LoiKhuon(f"không có đoạn `{did}`")


def _lay(o, duong):
    for k in duong.split("."):
        if isinstance(o, list):
            o = o[int(k)]
        elif isinstance(o, dict):
            if k not in o:
                return None, False
            o = o[k]
        else:
            return None, False
    return copy.deepcopy(o), True


def _dat(o, duong, gt):
    ks = duong.split(".")
    for k in ks[:-1]:
        if isinstance(o, list):
            o = o[int(k)]
        else:
            if not isinstance(o.get(k), (dict, list)):
                o[k] = {}
            o = o[k]
    k = ks[-1]
    if isinstance(o, list):
        if gt is None:
            o.pop(int(k))
        else:
            o[int(k)] = gt
    elif gt is None:
        o.pop(k, None)
    else:
        o[k] = gt


def _kiem_doan(x):
    if not isinstance(x, dict):
        raise LoiKhuon("đoạn phải là object")
    for k in ("t", "dai"):
        if k in x and not isinstance(x[k], (int, float)):
            raise LoiKhuon(f"đoạn `{x.get('id')}`: `{k}` phải là số giây")
    if "dai" in x and x["dai"] <= 0:
        raise LoiKhuon(f"đoạn `{x.get('id')}`: `dai` phải > 0")


# ───────────────────────────── áp thao tác ─────────────────────────────
def _ap_mot(d, op):
    """áp MỘT thao tác lên d (sửa tại chỗ) → thao tác NGƯỢC (để hoàn tác)"""
    loai = op.get("op")
    if loai == "them_ranh":
        r = copy.deepcopy(op.get("ranh") or {})
        r.setdefault("id", "r_" + uuid.uuid4().hex[:6])
        if r.get("loai") not in LOAI_RANH:
            raise LoiKhuon(f"rãnh: `loai` phải là một trong {LOAI_RANH}")
        if any(x.get("id") == r["id"] for x in d["ranh"]):
            raise LoiKhuon(f"rãnh `{r['id']}` đã có")
        r.setdefault("doan", [])
        for x in r["doan"]:
            _kiem_doan(x)
        d["ranh"].append(r)
        return {"op": "xoa_ranh", "id": r["id"]}
    if loai == "xoa_ranh":
        i, r = tim_ranh(d, op.get("id"))
        d["ranh"].pop(i)
        return {"op": "_chen_ranh", "ranh": r, "vi_tri": i}
    if loai == "_chen_ranh":                         # chỉ dùng khi hoàn tác
        d["ranh"].insert(int(op["vi_tri"]), copy.deepcopy(op["ranh"]))
        return {"op": "xoa_ranh", "id": op["ranh"]["id"]}
    if loai == "them_doan":
        _, r = tim_ranh(d, op.get("ranh"))
        x = copy.deepcopy(op.get("doan") or {})
        x.setdefault("id", "d_" + uuid.uuid4().hex[:6])
        _kiem_doan(x)
        if any(y.get("id") == x["id"] for rr in d["ranh"] for y in rr.get("doan") or []):
            raise LoiKhuon(f"đoạn `{x['id']}` đã có")
        vt = op.get("vi_tri")
        r["doan"].insert(len(r["doan"]) if vt is None else int(vt), x)
        return {"op": "xoa_doan", "id": x["id"]}
    if loai == "xoa_doan":
        r, i, x = tim_doan(d, op.get("id"))
        r["doan"].pop(i)
        return {"op": "them_doan", "ranh": r["id"], "doan": x, "vi_tri": i}
    if loai in ("sua_doan", "dat"):
        dat = op.get("dat")
        if not isinstance(dat, dict) or not dat:
            raise LoiKhuon(f"{loai}: cần `dat` = {{\"đường.chấm\": giá trị}}")
        if loai == "sua_doan":
            _, _, goc = tim_doan(d, op.get("id"))
        else:
            goc = d
            if any(k.split(".")[0] in ("schema", "id", "ranh") for k in dat):
                raise LoiKhuon("dat: không đặt được `schema`, `id`, `ranh` (dùng thao tác rãnh/đoạn)")
        cu = {}
        for k, gt in dat.items():
            gt_cu, co = _lay(goc, k)
            cu[k] = gt_cu if co else None
            _dat(goc, k, copy.deepcopy(gt))
        if loai == "sua_doan":
            _kiem_doan(goc)
            return {"op": "sua_doan", "id": op["id"], "dat": cu}
        return {"op": "dat", "dat": cu}
    if loai == "tach_doan":
        r, i, x = tim_doan(d, op.get("id"))
        t = float(op.get("t"))
        t0, dai = float(x.get("t", 0)), float(x.get("dai", 0))
        if not (t0 < t < t0 + dai):
            raise LoiKhuon(f"tach_doan: t={t} không nằm trong đoạn `{x['id']}` ({t0}–{t0 + dai})")
        hai = copy.deepcopy(x)
        hai["id"] = op.get("id_moi") or ("d_" + uuid.uuid4().hex[:6])
        x["dai"] = t - t0
        hai["t"], hai["dai"] = t, t0 + dai - t
        if "vao" in hai:                             # đoạn video: điểm vào nguồn dời theo
            hai["vao"] = float(hai["vao"]) + (t - t0) * float(hai.get("toc_do", 1.0))
        r["doan"].insert(i + 1, hai)
        return {"op": "_gop_doan", "id": x["id"], "id_hai": hai["id"], "dai": dai}
    if loai == "_gop_doan":                          # chỉ dùng khi hoàn tác tách
        r, i, x = tim_doan(d, op["id"])
        _, j, _ = tim_doan(d, op["id_hai"])
        t_tach = float(x.get("t", 0)) + float(x.get("dai", 0))
        r["doan"].pop(j)
        x["dai"] = op["dai"]
        return {"op": "tach_doan", "id": x["id"], "t": t_tach, "id_moi": op["id_hai"]}
    raise LoiKhuon(f"thao tác `{loai}` không có")


DS_AM = ("nhac", "nhac_them", "sfx", "loi_doc")


def _doan_am(ds, tong):
    """{nhac: {...}, sfx: [...], …} (từ vựng v3) → các đoạn của rãnh `am` (cùng cách dịch với cau_v3.tu_cong_thuc)"""
    ra = []
    nh = ds.get("nhac")
    if isinstance(nh, dict) and nh:
        tu, den = nh.get("tu"), nh.get("den")
        ra.append({"id": "a_" + uuid.uuid4().hex[:6], "loai": "nhac", "am": nh, "t": round(float(tu or 0), 4),
                   "dai": round(max(float(den if den is not None else tong) - float(tu or 0), 0.1), 4), "ca_video": tu is None and den is None})
    for i, x in enumerate(ds.get("nhac_them") or []):
        ra.append({"id": "a_" + uuid.uuid4().hex[:6], "loai": "nhac_them", "am": x, "t": round(float(x.get("tu", 0)), 4), "_thu_tu": i,
                   "dai": round(max(float(x.get("den", tong)) - float(x.get("tu", 0)), 0.1), 4)})
    for i, x in enumerate(ds.get("sfx") or []):
        ra.append({"id": "a_" + uuid.uuid4().hex[:6], "loai": "sfx", "am": x, "t": round(float(x.get("t", 0)), 4),
                   "dai": round(float(x.get("dai") or 1.0), 4), "_thu_tu": i})
    for i, x in enumerate(ds.get("loi_doc") or []):
        tu = float(x.get("tu", 0))
        ra.append({"id": "a_" + uuid.uuid4().hex[:6], "loai": "loi_doc", "am": x, "t": round(tu, 4), "_thu_tu": i,
                   "dai": round(max(float(x["den"]) - tu, 0.1), 4) if x.get("den") is not None else 1.0})
    return ra


def _mo_rong_am(d, op):
    """1.3.0: AI hay đặt nhạc nền / SFX vào `am_chung` (trường dự án) → chúng KHÔNG hiện trên dòng thời gian (người không thấy, không chỉnh
    được) và cầu dựng trộn lẫn kiểu (lỗi «am.sfx[k]: phải là object» khi người thêm tiếng động). Đổi thao tác đó thành thao tác trên
    rãnh `am`: mỗi nhạc / SFX một đoạn; ghi cả danh sách = thay các đoạn cùng loại. Không phải trường hợp này → trả nguyên [op]."""
    if op.get("op") != "dat" or not isinstance(op.get("dat"), dict):
        return [op]
    ds, con = {}, {}
    for k, v in op["dat"].items():
        p = k.split(".")
        if p[0] == "am_chung" and len(p) == 1 and isinstance(v, dict):
            v = dict(v)
            for a in DS_AM:
                if v.get(a):
                    ds[a] = v.pop(a)
            con[k] = v
        elif p[0] == "am_chung" and len(p) == 2 and p[1] in DS_AM and v:
            ds[p[1]] = v
        else:
            con[k] = v
    if not ds:
        return [op]
    ops = [{"op": "dat", "dat": con}] if con else []
    r = next((x for x in d.get("ranh") or [] if x.get("loai") == "am"), None)
    if r is None:
        rid = "r_am" if not any(x.get("id") == "r_am" for x in d.get("ranh") or []) else "r_am_" + uuid.uuid4().hex[:4]
        ops.append({"op": "them_ranh", "ranh": {"id": rid, "loai": "am", "ten": "Âm thanh", "doan": []}})
    else:
        rid = r["id"]
        ops += [{"op": "xoa_doan", "id": x["id"]} for x in r.get("doan") or [] if x.get("loai") in ds]
    tong = sum(float(x.get("dai", 0)) for rr in d.get("ranh") or [] if rr.get("loai") == "video" for x in rr.get("doan") or [] if not x.get("tat"))
    ops += [{"op": "them_doan", "ranh": rid, "doan": x} for x in _doan_am(ds, tong or 60.0)]
    return ops


def ap_dung(d, ops):
    """áp MỘT LÔ thao tác: tất cả hoặc không gì (lỗi ở thao tác thứ k → d giữ nguyên). → (d mới, [thao tác ngược theo thứ tự hoàn tác])"""
    moi_d = copy.deepcopy(d)
    nguoc = []
    for k, op0 in enumerate(ops or []):
        try:
            for op in _mo_rong_am(moi_d, op0):
                nguoc.append(_ap_mot(moi_d, op))
        except LoiKhuon as e:
            raise LoiKhuon(f"thao tác #{k + 1} ({op0.get('op')}): {e}") from None
        except (TypeError, ValueError, KeyError, IndexError, AttributeError) as e:
            raise LoiKhuon(f"thao tác #{k + 1} ({op0.get('op') if isinstance(op0, dict) else op0}): sai khuôn ({type(e).__name__}: {e})") from None
    return moi_d, list(reversed(nguoc))


# ───────────────────────────── nhật ký + hoàn tác ─────────────────────────────
def _nk(thu_muc):
    return _p(thu_muc, "thao-tac.jsonl")


def _doc_nk(thu_muc):
    try:
        with open(_nk(thu_muc), encoding="utf-8") as f:
            return [json.loads(l) for l in f if l.strip()]
    except FileNotFoundError:
        return []


def thuc_hien(thu_muc, ops, boi="ai", ghi_chu="", gop=False):
    """áp lô thao tác lên dự án trên đĩa + ghi nhật ký. boi: "ai" | "nguoi" | "may". gop=True: lô này đi KÈM lô ngay trước
    (vd máy bám chỗ lặng sau khi người cắt) — hoàn tác/làm lại cùng nhau. → (d mới, số lô)"""
    if boi not in ("ai", "nguoi", "may"):
        raise LoiKhuon("boi phải là ai | nguoi | may")
    with _KHOA:
        d = doc(thu_muc)
        d2, nguoc = ap_dung(d, ops)
        nk = _doc_nk(thu_muc)
        so = (max((x["so"] for x in nk), default=0)) + 1
        ghi(thu_muc, d2)
        x = {"so": so, "luc": time.time(), "boi": boi, "ghi_chu": ghi_chu, "ops": ops, "nguoc": nguoc}
        if gop:
            x["gop"] = True
        with open(_nk(thu_muc), "a", encoding="utf-8") as f:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
        return d2, so


def _ngan_xep(nk):
    """dựng lại ngăn hoàn tác / làm lại từ nhật ký (chỉ thêm, không xoá). Mỗi mục = danh sách số lô áp cùng nhau.
    → (hoàn tác[], làm lại[]) — mỗi phần tử là [số lô…] theo thứ tự áp."""
    hoan, lai = [], []
    for x in nk:
        if x.get("hoan_tac_lo") and not x.get("nhom_hoan"):    # bản ghi hoàn tác kiểu cũ (một lô)
            if hoan:
                hoan.pop()
                lai.append([x["so"]])
            continue
        if x.get("hoan_tac_lo"):
            if x.get("dau_nhom"):
                if hoan:
                    lai.append([y["so"] for y in nk if y.get("nhom_hoan") == x["dau_nhom"]])
                    hoan.pop()
            continue
        if x.get("lam_lai_lo"):
            if x.get("dau_nhom"):
                if lai:
                    lai.pop()
                    hoan.append([y["so"] for y in nk if y.get("nhom_lai") == x["dau_nhom"]])
            continue
        if x.get("gop") and hoan:
            hoan[-1].append(x["so"])
        else:
            hoan.append([x["so"]])
            lai = []
    return hoan, lai


def _ap_nguoc_nhom(thu_muc, nk, cac_so, boi, khoa_lo, khoa_nhom):
    """áp thao tác NGƯỢC của các lô (theo thứ tự ngược) — ghi mỗi lô một bản ghi, cùng mã nhóm"""
    theo_so = {x["so"]: x for x in nk}
    d = doc(thu_muc)
    so = max(y["so"] for y in nk)
    nhom = f"{so + 1}"
    for i, s in enumerate(reversed(cac_so)):
        x = theo_so[s]
        d, nguoc = ap_dung(d, x["nguoc"])
        so += 1
        ban_ghi = {"so": so, "luc": time.time(), "boi": boi, khoa_lo: s, "ops": x["nguoc"], "nguoc": nguoc, khoa_nhom: nhom}
        if i == 0:
            ban_ghi["dau_nhom"] = nhom
        with open(_nk(thu_muc), "a", encoding="utf-8") as f:
            f.write(json.dumps(ban_ghi, ensure_ascii=False) + "\n")
        nk.append(ban_ghi)
    ghi(thu_muc, d)
    return d


def hoan_tac(thu_muc, boi="nguoi"):
    """hoàn tác bước gần nhất (một bước = một lô người dùng + các lô máy đi kèm). Nhật ký chỉ thêm, không xoá. → (d, số lô đầu) | (None, None)"""
    with _KHOA:
        nk = _doc_nk(thu_muc)
        hoan, _ = _ngan_xep(nk)
        if not hoan:
            return None, None
        cac = hoan[-1]
        return _ap_nguoc_nhom(thu_muc, nk, cac, boi, "hoan_tac_lo", "nhom_hoan"), cac[0]


def lam_lai(thu_muc, boi="nguoi"):
    """làm lại bước vừa hoàn tác (chỉ khi sau đó chưa có sửa mới). → (d, số lô) | (None, None)"""
    with _KHOA:
        nk = _doc_nk(thu_muc)
        _, lai = _ngan_xep(nk)
        if not lai:
            return None, None
        cac = lai[-1]                                     # các bản ghi hoàn tác của bước đó → áp NGƯỢC của chúng = làm lại
        return _ap_nguoc_nhom(thu_muc, nk, cac, boi, "lam_lai_lo", "nhom_lai"), cac[0]


def co_the(thu_muc):
    """→ {"hoan_tac": bool, "lam_lai": bool} cho nút trên giao diện"""
    hoan, lai = _ngan_xep(_doc_nk(thu_muc))
    return {"hoan_tac": bool(hoan), "lam_lai": bool(lai)}


def ai_sua_gi(thu_muc, boi="nguoi", sau_lo=0):
    """các đường trường người dùng (hoặc AI) đã sửa sau lô `sau_lo` → [(id đoạn | "du_an", đường)] — AI đọc để không phá lại chỗ người sửa tay"""
    ra = []
    for x in _doc_nk(thu_muc):
        if x["so"] <= sau_lo or x.get("boi") != boi:
            continue
        for op in x.get("ops") or []:
            if op.get("op") == "sua_doan":
                ra += [(op.get("id"), k) for k in (op.get("dat") or {})]
            elif op.get("op") == "dat":
                ra += [("du_an", k) for k in (op.get("dat") or {})]
            elif op.get("op") in ("them_doan", "xoa_doan", "tach_doan"):
                ra.append(((op.get("doan") or {}).get("id") or op.get("id"), op["op"]))
    return ra
