# -*- coding: utf-8 -*-
"""Camera: keyframes [{"t","z","x","y","ease","dai"}] → chuỗi filter ffmpeg.
Đã thử trên ffmpeg 8.1: `crop` KHÔNG nhận w/h động (lỗi "Error when evaluating the expression"), `scale eval=frame + crop`
chạy đúng nhưng chậm (~0.5× thời gian thực ở 1080×1920), `zoompan` đúng và nhanh (~10× thời gian thực) → dùng zoompan.
Chuỗi trả về: [cắt tỉ lệ khung (cover)] , fps , zoompan=z:x:y:d=1:s=WxH:fps   hoặc   crop tĩnh + scale khi không có zoom."""
import math


def _ease_expr(ten, u):
    """biểu thức ffmpeg của ease(u) với u đã clip 0..1 (chuỗi)"""
    if ten in (None, "", "linear"):
        return u
    if ten == "in":
        return f"pow({u},3)"
    if ten == "out":
        return f"(1-pow(1-{u},3))"
    if ten == "in_out":
        return f"if(lt({u},0.5),4*pow({u},3),1-pow(-2*{u}+2,3)/2)"
    if ten == "back":
        c1 = 1.70158; c3 = c1 + 1
        return f"(1+{c3}*pow({u}-1,3)+{c1}*pow({u}-1,2))"
    if ten == "expo":
        return f"if(gte({u},1),1,1-pow(2,-10*{u}))"
    if ten in ("spring", "step"):                  # 1.2.22: trước rơi về linear lặng lẽ (hợp đồng cho phép, ffmpeg không có)
        from dung import anim
        if ten == "step":
            return f"if(gte({u},1),1,0)"
        e = anim.MAC_DINH["ease"]
        return f"if(gte({u},1),1,1-exp(-{e['spring_tat_dan']}*{u})*cos(2*PI*{e['spring_tan_so']}*{u}))"
    return u


def _thieu_ease(i):
    try:
        from dung.chu import ThieuTruong
    except Exception:
        return RuntimeError("thieu_truong: camera[%d].ease" % i)
    return ThieuTruong("camera[%d].ease" % i, "keyframe camera có dai > 0 phải ghi ease (hoặc quyet_dinh camera.ease, cong_thuc điền)", "camera")


def _chuan(keyframes, ease_mac_dinh=None):
    """1.2.21: ease KHÔNG còn mặc định "out" — keyframe trượt (dai > 0) thiếu ease → ease_mac_dinh (quyet_dinh camera.ease, nơi gọi truyền)
    → thiếu nữa → ThieuTruong(camera[i].ease). Keyframe cắt (dai = 0) không cần ease."""
    kfs = []
    for i, k in enumerate(sorted(keyframes or [], key=lambda k: float(k.get("t", 0)))):
        dai = max(0.0, float(k.get("dai", 0) or 0))
        e = k.get("ease") or ease_mac_dinh
        if dai > 0 and not e:
            raise _thieu_ease(i)
        kfs.append({"t": float(k.get("t", 0)), "z": max(1.0, float(k.get("z", 1.0))), "x": float(k.get("x", 0.5)), "y": float(k.get("y", 0.5)),
                    "ease": e or "linear", "dai": dai})
    if not kfs or kfs[0]["t"] > 0:
        kfs.insert(0, {"t": 0.0, "z": 1.0, "x": 0.5, "y": 0.5, "ease": "linear", "dai": 0.0})
    return kfs


def _diem_dau(kfs, truong):
    """giá trị ĐANG CÓ lúc mỗi keyframe bắt đầu trượt (1.2.22): keyframe sau tới khi keyframe trước chưa trượt xong thì trượt tiếp
    từ chỗ đang dừng, không nhảy về đích cũ (trước đây giật một cú khi hai keyframe chồng nhau)"""
    from dung import anim
    dau = [kfs[0][truong]]
    for i in range(1, len(kfs)):
        k0 = kfs[i - 1]
        if k0["dai"] <= 0:
            v = k0[truong]
        else:
            u = (kfs[i]["t"] - k0["t"]) / k0["dai"]
            v = dau[i - 1] + (k0[truong] - dau[i - 1]) * anim.ease(k0["ease"], min(1.0, max(0.0, u)))
        dau.append(v)
    return dau


def _piecewise(kfs, truong, bien="time"):
    """giá trị trường theo thời gian: tại t_i trượt từ giá trị đang có (_diem_dau) tới giá trị mới trong dai_i"""
    dau = _diem_dau(kfs, truong)
    expr = f"{kfs[0][truong]:.6f}"
    for i, k in enumerate(kfs[1:], 1):
        moi = k[truong]; t = k["t"]; dai = k["dai"]; gia = dau[i]
        if dai <= 0:
            seg = f"{moi:.6f}"
        else:
            u = f"clip(({bien}-{t:.4f})/{dai:.4f},0,1)"
            seg = f"({gia:.6f}+({moi:.6f}-{gia:.6f})*{_ease_expr(k['ease'], u)})"
        expr = f"if(lt({bien},{t:.4f}),{expr},{seg})"
    return expr


def can_zoom(keyframes, ease_mac_dinh=None):
    kfs = _chuan(keyframes, ease_mac_dinh)
    return any(abs(k["z"] - 1.0) > 1e-4 or abs(k["x"] - 0.5) > 1e-4 or abs(k["y"] - 0.5) > 1e-4 for k in kfs)


def bieu_thuc_crop(keyframes, W, H, fps=30, ease_mac_dinh=None):
    """→ chuỗi filter video (không có nhãn) áp lên nguồn đã concat. Luôn kết thúc ở kích thước W×H.
    ease_mac_dinh: quyet_dinh["camera"]["ease"] của kênh (ghep.py truyền) cho keyframe thiếu ease."""
    W, H = int(W), int(H)
    cover = f"crop=w='min(iw,ih*{W}/{H})':h='min(ih,iw*{H}/{W})'"      # cắt về tỉ lệ khung (tâm)
    kfs = _chuan(keyframes, ease_mac_dinh)
    if not can_zoom(kfs, ease_mac_dinh):
        return f"{cover},scale={W}:{H}:flags=bicubic,fps={fps}"
    dong = len(kfs) > 1 and any(abs(k["z"] - kfs[0]["z"]) > 1e-4 or abs(k["x"] - kfs[0]["x"]) > 1e-4 or abs(k["y"] - kfs[0]["y"]) > 1e-4 for k in kfs)
    if not dong:   # zoom tĩnh: crop + scale (nhanh, nét)
        k = kfs[0]; z = k["z"]
        return (f"{cover},crop=w='iw/{z:.5f}':h='ih/{z:.5f}':x='iw*{k['x']:.5f}-iw/{z:.5f}/2':y='ih*{k['y']:.5f}-ih/{z:.5f}/2',"
                f"scale={W}:{H}:flags=bicubic,fps={fps}")
    try:
        import chung as _ch
        co_pp = _ch.co_filter("perspective")
    except Exception:
        co_pp = True
    if not co_pp:                                  # ffmpeg bản thiếu perspective (vd bản LGPL) → zoompan cũ (pixel nguyên) thay vì hỏng cảnh có zoom
        z = _piecewise(kfs, "z"); cx = _piecewise(kfs, "x"); cy = _piecewise(kfs, "y")
        zp = (f"zoompan=z='{z}':x='clip(iw*({cx})-iw/zoom/2,0,iw-iw/zoom)':y='clip(ih*({cy})-ih/zoom/2,0,ih-ih/zoom)'"
              f":d=1:s={W}x{H}:fps={fps}")
        return f"{cover},fps={fps},{zp}"
    # 1.2.22: perspective (nội suy dưới pixel, mỗi khung) thay zoompan — zoompan cắt vùng theo pixel NGUYÊN nên zoom/pan chậm bước
    # không đều (đo: 0,36 ↔ 1,3 px/khung xen kẽ khi đúng ra ~0,8 px) = "giật". Thời gian = số khung / fps (sau fps, bắt đầu 0).
    bien = f"(in/{fps})"
    z = _piecewise(kfs, "z", bien); cx = _piecewise(kfs, "x", bien); cy = _piecewise(kfs, "y", bien)
    w_, h_ = f"W/({z})", f"H/({z})"
    x0, y0 = f"clip(W*({cx})-{w_}/2,0,W-{w_})", f"clip(H*({cy})-{h_}/2,0,H-{h_})"
    pp = (f"perspective=x0='{x0}':y0='{y0}':x1='{x0}+{w_}':y1='{y0}':x2='{x0}':y2='{y0}+{h_}':x3='{x0}+{w_}':y3='{y0}+{h_}'"
          f":interpolation=cubic:sense=source:eval=frame")
    return f"{cover},fps={fps},{pp},scale={W}:{H}:flags=bicubic"


def gia_tri_tai(keyframes, t, ease_mac_dinh=None):
    """(z, cx, cy) tại t — bản Python, cùng công thức (dùng cho giải vị trí lớp/mặt)"""
    from dung import anim
    kfs = _chuan(keyframes, ease_mac_dinh)
    ra = []
    for tr in ("z", "x", "y"):                    # 1.2.22: đúng công thức _piecewise (trượt từ giá trị đang có) — lớp bám mặt khớp khung thật
        dau = _diem_dau(kfs, tr)
        v = kfs[0][tr]
        for i, k in enumerate(kfs[1:], 1):
            if t < k["t"]:
                break
            u = anim.ease(k["ease"], (t - k["t"]) / k["dai"]) if k["dai"] > 0 else 1.0
            v = dau[i] + (k[tr] - dau[i]) * u
        ra.append(v)
    return tuple(ra)
