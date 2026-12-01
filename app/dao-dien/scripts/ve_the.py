#!/usr/bin/env python3
"""Vẽ ảnh thẻ (PNG dọc, rộng 1080px) cho Agent Đạo Diễn GenOS.

Cách dùng:
    python3 ve_the.py the.json [--out ket_qua.png]
    (đọc JSON từ stdin: python3 ve_the.py - < the.json)

Không ghi --out thì tự lưu vào thư mục đầu ra: /mnt/user-data/outputs trên
Claude web và app, nếu không có thì thư mục outputs ở chỗ đang chạy.
In ra đường dẫn ảnh ở dòng cuối.

the.json gồm các trường (trường nào không có thì bỏ qua phần đó):
    loai        "kham_kenh" | "cham_diem" | "so_lieu_tuan" | "the"
    tieu_de     tiêu đề lớn
    phu_de      dòng phụ dưới tiêu đề (nền tảng · ngày)
    diem_tong   số 0-100 (vẽ vòng điểm)
    xep_loai    nhãn kết luận ngắn
    chi_so      [{"ten", "gia_tri", "ghi_chu"}]   tối đa 4 ô
    tieu_chi    [{"ten", "diem" (0-10), "ghi_chu"}]
    muc         [{"ten", "kieu": "tot|can_sua|ke_hoach|thuong", "dong": [..]}]
    chan_trang  chữ cuối thẻ
Chỉ cần Pillow. Phông Be Vietnam Pro nằm ở ../assets/fonts.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile


def pip_install(pkg):
    for extra in ([], ["--user"], ["--break-system-packages"]):
        try:
            r = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", pkg] + extra,
                               capture_output=True, text=True, timeout=180)
            if r.returncode == 0:
                return True
        except Exception:
            return False
    return False


try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover
    if pip_install("pillow"):
        from PIL import Image, ImageDraw, ImageFont  # noqa: E402
    else:
        sys.exit("Thiếu thư viện Pillow và không tự cài được. Trình bày kết quả dạng thẻ chữ thay cho ảnh.")


def output_dir():
    """Thư mục lưu file gửi người dùng."""
    env = os.environ.get("AGENT_DAO_DIEN_OUT")
    if env:
        try:
            os.makedirs(env, exist_ok=True)
        except OSError:
            pass
    for p in (env, "/mnt/user-data/outputs"):
        if p and os.path.isdir(p) and os.access(p, os.W_OK):
            return p
    p = os.path.join(os.getcwd(), "outputs")
    try:
        os.makedirs(p, exist_ok=True)
        if os.access(p, os.W_OK):
            return p
    except OSError:
        pass
    p = os.path.join(tempfile.gettempdir(), "agent_dao_dien")
    os.makedirs(p, exist_ok=True)
    return p

W = 1080
PAD = 64
INNER = W - 2 * PAD

C = {
    "nen": (245, 242, 237),
    "dau": (23, 22, 28),
    "chu": (33, 30, 27),
    "phu": (116, 109, 101),
    "nhat": (185, 180, 172),
    "the": (255, 255, 255),
    "vien": (230, 225, 218),
    "cam": (242, 138, 30),
    "xanh": (46, 158, 106),
    "vang": (224, 154, 46),
    "do": (214, 80, 72),
    "lam": (58, 111, 216),
    "ray": (236, 232, 226),
}
KIEU = {
    "tot": ("xanh", "●"),
    "can_sua": ("do", "●"),
    "ke_hoach": ("lam", "●"),
    "thuong": ("chu", "●"),
}

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.normpath(os.path.join(HERE, "..", "assets", "fonts"))
FALLBACKS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
]


def font(weight, size):
    name = {"r": "BeVietnamPro-Regular.ttf", "s": "BeVietnamPro-SemiBold.ttf", "b": "BeVietnamPro-Bold.ttf"}[weight]
    for p in [os.path.join(FONT_DIR, name)] + FALLBACKS:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default()


def wrap(text, f, width):
    text = clean(text).strip()
    if not text:
        return []
    out = []
    for para in text.split("\n"):
        words = para.split()
        line = ""
        for w in words:
            trial = (line + " " + w).strip()
            if f.getlength(trial) <= width:
                line = trial
            else:
                if line:
                    out.append(line)
                # một từ quá dài thì cắt theo ký tự
                while f.getlength(w) > width and len(w) > 1:
                    cut = len(w)
                    while cut > 1 and f.getlength(w[:cut]) > width:
                        cut -= 1
                    out.append(w[:cut])
                    w = w[cut:]
                line = w
        if line:
            out.append(line)
    return out


def line_h(f, extra=10):
    a, d = f.getmetrics()
    return a + d + extra


def score_color(v10):
    if v10 >= 8:
        return C["xanh"]
    if v10 >= 5:
        return C["vang"]
    return C["do"]


LOAI = "kham_kenh"


def total_color(v100):
    if LOAI == "cham_diem":
        # Chấm video trước khi đăng: từ 75 đăng được, 55-74 sửa rồi đăng, dưới 55 không nên đăng
        if v100 >= 75:
            return C["xanh"]
        if v100 >= 55:
            return C["vang"]
        return C["do"]
    # Khám kênh: <40 làm lại nền móng, 40-59 sửa nhiều, 60-79 khá, từ 80 tốt
    if v100 >= 80:
        return C["xanh"]
    if v100 >= 60:
        return C["vang"]
    if v100 >= 40:
        return C["cam"]
    return C["do"]


_REPL = {"→": "›", "⇒": "›", "➜": "›", "➡": "›", "←": "‹", "⇐": "‹", "•": "·", "✔": "", "✅": "", "❌": ""}


def clean(s):
    """Bỏ emoji và thay mũi tên bằng ký tự phông có sẵn, tránh ô trống trên ảnh."""
    s = str(s or "")
    for k, v in _REPL.items():
        s = s.replace(k, v)
    out = []
    for ch in s:
        o = ord(ch)
        if o >= 0x1F000 or 0x2600 <= o <= 0x27BF or o in (0xFE0F, 0x200D, 0x20E3):
            continue
        out.append(ch)
    return " ".join("".join(out).split()) if "\n" not in s else "".join(out)


def today_vn():
    tz = datetime.timezone(datetime.timedelta(hours=7))
    return datetime.datetime.now(tz).strftime("%d/%m/%Y")


def draw_text_lines(d, x, y, lines, f, fill, extra=10):
    for ln in lines:
        d.text((x, y), ln, font=f, fill=fill)
        y += line_h(f, extra)
    return y


def render(data, out_path):
    global LOAI
    LOAI = str(data.get("loai") or "kham_kenh")
    img = Image.new("RGB", (W, 8000), C["nen"])
    d = ImageDraw.Draw(img)

    f_brand = font("b", 24)
    f_title = font("b", 52)
    f_sub = font("r", 28)
    f_pill = font("s", 28)
    f_big = font("b", 84)
    f_small = font("r", 24)
    f_val = font("b", 46)
    f_lbl = font("s", 30)
    f_txt = font("r", 30)
    f_note = font("r", 26)
    f_head = font("b", 34)

    diem = data.get("diem_tong")
    has_ring = isinstance(diem, (int, float))
    ring_d = 210
    title_w = INNER - (ring_d + 40 if has_ring else 0)

    # ---- phần đầu (nền tối) ----
    y = PAD
    title_lines = wrap(data.get("tieu_de", "Agent Đạo Diễn GenOS"), f_title, title_w)
    sub_lines = wrap(data.get("phu_de", ""), f_sub, title_w)
    pill = data.get("xep_loai")
    head_h = PAD + line_h(f_brand, 18) + len(title_lines) * line_h(f_title, 6) + len(sub_lines) * line_h(f_sub, 6)
    if pill:
        head_h += 70
    head_h = max(head_h + PAD - 10, (PAD + ring_d + PAD) if has_ring else 0)
    d.rectangle([0, 0, W, head_h], fill=C["dau"])
    d.text((PAD, y), "AGENT ĐẠO DIỄN GENOS", font=f_brand, fill=C["cam"])
    y += line_h(f_brand, 18)
    y = draw_text_lines(d, PAD, y, title_lines, f_title, (255, 255, 255), 6)
    y = draw_text_lines(d, PAD, y, sub_lines, f_sub, C["nhat"], 6)
    if pill:
        y += 16
        pw = f_pill.getlength(clean(pill)) + 44
        pw = min(pw, title_w)
        pill_txt = wrap(pill, f_pill, title_w - 44)[0]
        col = total_color(diem) if has_ring else C["cam"]
        d.rounded_rectangle([PAD, y, PAD + pw, y + 50], radius=25, fill=col)
        d.text((PAD + 22, y + 7), pill_txt, font=f_pill, fill=(255, 255, 255))
    if has_ring:
        v = max(0, min(100, float(diem)))
        cx0 = W - PAD - ring_d
        cy0 = (head_h - ring_d) // 2
        box = [cx0, cy0, cx0 + ring_d, cy0 + ring_d]
        d.ellipse(box, outline=(60, 58, 66), width=18)
        d.arc(box, start=-90, end=-90 + 360 * v / 100.0, fill=total_color(v), width=18)
        s = str(int(round(v)))
        tw = f_big.getlength(s)
        d.text((cx0 + (ring_d - tw) / 2, cy0 + ring_d / 2 - 62), s, font=f_big, fill=(255, 255, 255))
        sw = f_small.getlength("/100")
        d.text((cx0 + (ring_d - sw) / 2, cy0 + ring_d / 2 + 34), "/100", font=f_small, fill=C["nhat"])
    y = head_h + 40

    # ---- ô chỉ số ----
    chi_so = (data.get("chi_so") or [])[:4]
    if chi_so:
        n = len(chi_so)
        per_row = 2 if n == 4 else n  # 4 ô thì xếp 2x2 cho đỡ chật
        gap = 20
        cw = (INNER - gap * (per_row - 1)) / per_row
        tile_h = 0
        prepared = []
        for c in chi_so:
            vl = wrap(str(c.get("gia_tri", "")), f_val, cw - 40)[:2]
            ll = wrap(c.get("ten", ""), f_note, cw - 40)[:2]
            nl = wrap(c.get("ghi_chu", ""), f_small, cw - 40)[:2]
            h = 28 + len(vl) * line_h(f_val, 0) + len(ll) * line_h(f_note, 4) + len(nl) * line_h(f_small, 4) + 24
            tile_h = max(tile_h, h)
            prepared.append((vl, ll, nl, str(c.get("ghi_chu", ""))))
        rows_n = (n + per_row - 1) // per_row
        for i, (vl, ll, nl, raw) in enumerate(prepared):
            r, col_i = divmod(i, per_row)
            x0 = PAD + col_i * (cw + gap)
            y0 = y + r * (tile_h + gap)
            d.rounded_rectangle([x0, y0, x0 + cw, y0 + tile_h], radius=22, fill=C["the"], outline=C["vien"], width=2)
            yy = y0 + 28
            yy = draw_text_lines(d, x0 + 20, yy, vl, f_val, C["chu"], 0)
            yy = draw_text_lines(d, x0 + 20, yy, ll, f_note, C["phu"], 4)
            col = C["xanh"] if raw.strip().startswith("+") else C["do"] if raw.strip().startswith(("-", "−")) else C["phu"]
            draw_text_lines(d, x0 + 20, yy, nl, f_small, col, 4)
        y += rows_n * tile_h + (rows_n - 1) * gap + 36

    # ---- tiêu chí ----
    tieu_chi = data.get("tieu_chi") or []
    if tieu_chi:
        rows, skipped = [], []
        for t in tieu_chi:
            name = str(t.get("ten", ""))
            raw_sc = t.get("diem")
            try:
                sc = None if raw_sc is None else max(0.0, min(10.0, float(raw_sc)))
            except (TypeError, ValueError):
                sc = None
            if sc is None:
                # Tiêu chí chưa chấm được: gom vào một dòng cuối cho ảnh gọn
                skipped.append(clean(name))
                continue
            note = wrap(t.get("ghi_chu", "") or "", f_note, INNER - 64)[:2]
            nm = wrap(name, f_lbl, INNER - 64 - 120)[:2]
            h = len(nm) * line_h(f_lbl, 2) + 22 + (len(note) * line_h(f_note, 2) if note else 4) + 16
            rows.append((nm, sc, note, h))
        skip_lines = wrap("Chưa chấm được (thiếu dữ liệu): " + ", ".join(skipped), f_note, INNER - 64) if skipped else []
        skip_h = (len(skip_lines) * line_h(f_note, 2) + 8) if skip_lines else 0
        card_h = 32 + line_h(f_head, 16) + sum(r[3] for r in rows) + skip_h + 16
        d.rounded_rectangle([PAD, y, W - PAD, y + card_h], radius=26, fill=C["the"], outline=C["vien"], width=2)
        yy = y + 32
        d.text((PAD + 32, yy), "Chấm điểm chi tiết", font=f_head, fill=C["chu"])
        yy += line_h(f_head, 16)
        if skip_lines:
            draw_text_lines(d, PAD + 32, y + card_h - 16 - skip_h, skip_lines, f_note, C["phu"], 2)
        for nm, sc, note, h in rows:
            ytop = yy
            yy = draw_text_lines(d, PAD + 32, yy, nm, f_lbl, C["chu"], 2)
            if sc is None:
                s, scol = "–/10", C["phu"]
            else:
                s, scol = (str(int(sc)) if sc == int(sc) else f"{sc:.1f}") + "/10", score_color(sc)
            sw = f_lbl.getlength(s)
            d.text((W - PAD - 32 - sw, ytop), s, font=f_lbl, fill=scol)
            bx0, bx1 = PAD + 32, W - PAD - 32
            d.rounded_rectangle([bx0, yy + 2, bx1, yy + 14], radius=6, fill=C["ray"])
            if sc:
                d.rounded_rectangle([bx0, yy + 2, bx0 + (bx1 - bx0) * sc / 10.0, yy + 14], radius=6, fill=score_color(sc))
            yy += 22
            yy = draw_text_lines(d, PAD + 32, yy, note, f_note, C["phu"], 2) if note else yy + 4
            yy += 16
        y += card_h + 36

    # ---- các mục ----
    for m in data.get("muc") or []:
        key, dot = KIEU.get(m.get("kieu", "thuong"), KIEU["thuong"])
        col = C[key]
        items = []
        for ln in m.get("dong") or []:
            items.append(wrap(str(ln), f_txt, INNER - 64 - 36))
        head = wrap(m.get("ten", ""), f_head, INNER - 64 - 30)
        card_h = 32 + len(head) * line_h(f_head, 8) + 10 + sum(len(it) * line_h(f_txt, 8) + 12 for it in items) + 22
        d.rounded_rectangle([PAD, y, W - PAD, y + card_h], radius=26, fill=C["the"], outline=C["vien"], width=2)
        yy = y + 32
        d.ellipse([PAD + 32, yy + 14, PAD + 32 + 18, yy + 32], fill=col)
        yy = draw_text_lines(d, PAD + 32 + 30, yy, head, f_head, col if key != "chu" else C["chu"], 8)
        yy += 10
        for it in items:
            if not it:
                continue
            d.text((PAD + 32, yy), "–", font=f_txt, fill=col)
            yy = draw_text_lines(d, PAD + 32 + 36, yy, it, f_txt, C["chu"], 8)
            yy += 12
        y += card_h + 28

    # ---- chân thẻ ----
    foot = data.get("chan_trang") or "Agent Đạo Diễn GenOS"
    if "/" not in foot and today_vn() not in str(data.get("phu_de", "")):
        foot = f"{foot} · {today_vn()}"
    y += 8
    fw = f_small.getlength(foot)
    d.text(((W - fw) / 2, y), foot, font=f_small, fill=C["phu"])
    y += line_h(f_small, 0) + PAD - 20

    img = img.crop((0, 0, W, int(y)))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    img.save(out_path, "PNG", optimize=True)
    return out_path


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Vẽ ảnh thẻ Agent Đạo Diễn GenOS")
    ap.add_argument("json_path", help="file JSON mô tả thẻ, hoặc - để đọc từ stdin")
    ap.add_argument("--out", help="file PNG hoặc thư mục xuất ra (bỏ trống thì tự chọn thư mục đầu ra)")
    ap.add_argument("--ten", help="tên file PNG, lưu trong thư mục đầu ra tự chọn (ví dụ Kham-kenh-abc.png)")
    a = ap.parse_args()
    try:
        if a.json_path == "-":
            raw = sys.stdin.buffer.read().decode("utf-8-sig")
        else:
            with open(a.json_path, encoding="utf-8-sig") as fh:
                raw = fh.read()
        data = json.loads(raw)
    except FileNotFoundError:
        sys.exit(f"Không thấy file JSON: {a.json_path}")
    except json.JSONDecodeError as e:
        sys.exit(f"File JSON sai cú pháp (dòng {e.lineno}, cột {e.colno}): {e.msg}. Sửa lại JSON rồi chạy lại.")
    if not isinstance(data, dict):
        sys.exit("JSON phải là một đối tượng {...} có các trường loai, tieu_de, ...")

    out = a.out
    if not out and a.ten:
        ten = os.path.basename(a.ten.strip()) or "the.png"
        if not ten.lower().endswith(".png"):
            ten += ".png"
        out = os.path.join(output_dir(), ten)
    if not out or os.path.isdir(out) or out.endswith(("/", "\\")):
        base = out if out else output_dir()
        os.makedirs(base, exist_ok=True)
        loai = re.sub(r"[^a-z_]", "", str(data.get("loai") or "the")) or "the"
        stamp = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7))).strftime("%Y%m%d-%H%M%S")
        out = os.path.join(base, f"the-{loai.replace('_', '-')}-{stamp}.png")
    p = render(data, out)
    print("Đã tạo ảnh:", os.path.abspath(p))


if __name__ == "__main__":
    main()
