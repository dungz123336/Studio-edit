#!/usr/bin/env python3
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
"""TÌM VIDEO MẪU (1.4.2) — tìm video thật theo từ khoá trên YouTube (gồm Shorts) bằng yt-dlp có sẵn của Studio, kèm link, lượt xem, kênh.
Dùng cho thẻ «Tìm kênh, video mẫu» (trước đây chỉ đưa tên kênh / từ khoá vì tìm web không ra video lẻ).

    python tim_mau.py "<từ khoá>" --out "<thư mục kết quả>" [--so 15] [--shorts]

Ra: <out>/video-mau.csv + in danh sách (lượt xem giảm dần). TikTok / Facebook không có tìm kiếm mở cho máy (TikTok bắt captcha) — script
nói rõ, không giả số.
"""
import argparse, csv, json, os, subprocess, sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tu_khoa")
    ap.add_argument("--out", required=True)
    ap.add_argument("--so", type=int, default=15)
    ap.add_argument("--shorts", action="store_true", help="chỉ lấy Shorts (≤ 3 phút)")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    so = max(5, min(40, a.so))
    q = a.tu_khoa.strip() + (" #shorts" if a.shorts else "")
    try:
        r = subprocess.run([sys.executable, "-m", "yt_dlp", "--flat-playlist", "-J", "--no-warnings", f"ytsearch{so * 2}:{q}"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
                           creationflags=0x08000000 if os.name == "nt" else 0)
        d = json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else {}
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        d = {"_loi": f"{type(e).__name__}"}
    ds = []
    for e in d.get("entries") or []:
        if not isinstance(e, dict):
            continue
        giay = e.get("duration")
        if a.shorts and giay and giay > 180:
            continue
        ds.append({"tieu_de": (e.get("title") or "")[:160], "kenh": e.get("channel") or e.get("uploader") or "", "xem": e.get("view_count"),
                   "giay": giay, "link": e.get("url") or e.get("webpage_url") or ""})
    ds = sorted(ds, key=lambda x: -(x["xem"] or 0))[:so]
    if not ds:
        print(f"KHÔNG TÌM ĐƯỢC video mẫu cho «{a.tu_khoa}» trên YouTube ({d.get('_loi') or (r.stderr or '').strip()[-160:] if 'r' in dir() else ''}). "
              "TikTok / Facebook không có tìm kiếm mở cho máy — đưa tên kênh / từ khoá để người dùng tự tìm.")
        return 2
    os.makedirs(a.out, exist_ok=True)
    p = os.path.join(a.out, "video-mau.csv")
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["lượt xem", "giây", "kênh", "link", "tiêu đề"])
        for x in ds:
            w.writerow([x["xem"], x["giay"], x["kenh"], x["link"], x["tieu_de"]])
    print(f"ĐÃ TÌM {len(ds)} video mẫu thật trên YouTube cho «{a.tu_khoa}» (lượt xem giảm dần):")
    for x in ds:
        print(f"- {x['xem'] if x['xem'] is not None else '?'} lượt xem · {x['kenh']} · {x['tieu_de']} · {x['link']}")
    print(f"Bảng: {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
