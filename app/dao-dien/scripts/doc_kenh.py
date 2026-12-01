#!/usr/bin/env python3
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
"""ĐỌC KÊNH (1.4.2) — số liệu thật của một kênh TikTok / YouTube từ link, cho thẻ «Báo cáo kênh» của Đạo diễn.

    python doc_kenh.py "<link kênh>" --out "<thư mục kết quả>" [--so 30]

Ra:  <out>/kenh.json      {nen_tang, kenh, ten, theo_doi, tong_like, so_video, video: [...], nguon, luc}
     <out>/so-lieu.csv    ngày đăng, lượt xem, thích, bình luận, chia sẻ, lưu, thời lượng, link, tiêu đề (mới nhất trước)
In ra màn hình: bản tóm tắt ngắn + đường dẫn hai tệp (AI đọc tệp, tự nhận định — script KHÔNG đánh giá kênh).

Cách lấy:
- YouTube: yt-dlp (có sẵn trong Studio) đọc danh sách video kênh kèm lượt xem.
- TikTok: mở trang kênh bằng Edge/Chrome CHẠY NGẦM của máy (cùng bộ điều khiển trình duyệt Studio dùng cho lớp web), đọc đúng dữ liệu
  trang tải về (danh sách video + số liệu) — không đăng nhập, không gửi gì cho bên thứ ba. Thử yt-dlp trước nếu máy có bộ giả lập.
- Facebook / khác: thử yt-dlp; không được thì báo rõ để AI xin ảnh chụp số liệu.
Thoát mã 0 khi có ≥ 1 video; mã 2 khi không đọc được (in lý do).
"""
import argparse, csv, json, os, re, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(APP, "v3"))


def _nen_tang(url):
    u = url.lower()
    if "tiktok.com" in u:
        return "tiktok"
    if "youtube.com" in u or "youtu.be" in u:
        return "youtube"
    if "facebook.com" in u or "fb.watch" in u:
        return "facebook"
    return "khac"


def _ytdlp(url, so):
    """→ (danh sách video chuẩn hoá, thông tin kênh) qua yt-dlp; lỗi → ([], {"loi": …})"""
    lenh = [sys.executable, "-m", "yt_dlp", "--flat-playlist", "-J", "--playlist-end", str(so), "--no-warnings", url]
    try:
        r = subprocess.run(lenh, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
                           creationflags=0x08000000 if os.name == "nt" else 0)
    except (OSError, subprocess.SubprocessError) as e:
        return [], {"loi": f"yt-dlp không chạy: {type(e).__name__}"}
    if r.returncode != 0 or not r.stdout.strip():
        return [], {"loi": "yt-dlp: " + ((r.stderr or "").strip().splitlines() or ["không đọc được"])[-1][:200]}
    try:
        d = json.loads(r.stdout)
    except ValueError:
        return [], {"loi": "yt-dlp trả dữ liệu hỏng"}
    ds = []
    for e in (d.get("entries") or [])[:so]:
        if not isinstance(e, dict):
            continue
        ds.append({"id": e.get("id"), "tieu_de": (e.get("title") or "")[:200], "xem": e.get("view_count"), "thich": e.get("like_count"),
                   "binh_luan": e.get("comment_count"), "chia_se": e.get("repost_count"), "luu": None, "giay": e.get("duration"),
                   "ngay": time.strftime("%Y-%m-%d", time.localtime(e["timestamp"])) if e.get("timestamp") else (e.get("upload_date") or ""),
                   "link": e.get("url") or e.get("webpage_url")})
    return ds, {"ten": d.get("uploader") or d.get("channel") or d.get("title"), "theo_doi": d.get("channel_follower_count"), "nguon": "yt-dlp"}


def _so_gon(s):
    """«12.3K» / «1,2M» / «850» → số nguyên (None nếu không đọc được)"""
    m = re.fullmatch(r"\s*([\d.,]+)\s*([KkMmBb]?)\s*", str(s or ""))
    if not m:
        return None
    so_ = m.group(1)
    so_ = so_.replace(",", ".") if so_.count(",") == 1 and "." not in so_ and m.group(2) else so_.replace(",", "")
    try:
        return int(float(so_) * {"": 1, "k": 1e3, "m": 1e6, "b": 1e9}[m.group(2).lower()])
    except ValueError:
        return None


def _ngay_tu_id(vid):
    """id video TikTok mang giờ đăng ở 32 bit cao (giây Unix) → YYYY-MM-DD"""
    try:
        return time.strftime("%Y-%m-%d", time.localtime(int(vid) >> 32))
    except (ValueError, OverflowError, OSError):
        return ""


def _tiktok_trinh_duyet(url, so, han=60):
    """mở trang kênh TikTok bằng trình duyệt chạy ngầm, bắt các phản hồi /api/post/item_list của chính trang → video + số liệu"""
    from dung import web as W
    exe = W.tim_trinh_duyet()
    if not exe:
        return [], {"loi": "máy không có Edge / Chrome để đọc trang TikTok"}
    ho_so = tempfile.mkdtemp(prefix="studio-doc-kenh-")
    proc = None
    try:
        proc = subprocess.Popen([exe, "--headless=new", "--remote-debugging-port=0", "--remote-allow-origins=*", f"--user-data-dir={ho_so}",
                                 "--no-first-run", "--no-default-browser-check", "--window-size=1280,2000", "--lang=vi-VN", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000 if os.name == "nt" else 0)
        cong = None
        p_cong = os.path.join(ho_so, "DevToolsActivePort")
        for _ in range(150):
            if os.path.isfile(p_cong):
                try:
                    cong = int(open(p_cong).read().split()[0]); break
                except (ValueError, IndexError, OSError):
                    pass
            time.sleep(0.1)
        if not cong:
            return [], {"loi": "trình duyệt chạy ngầm không mở cổng điều khiển"}
        import urllib.request
        ds_t = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{cong}/json/list", timeout=10).read().decode())
        trang = next((t for t in ds_t if t.get("type") == "page"), None)
        if not trang:
            return [], {"loi": "trình duyệt không có trang"}
        ws = W._WS(trang["webSocketDebuggerUrl"], timeout=15)
        n = [0]

        def gui(method, **params):
            n[0] += 1
            ws.gui(json.dumps({"id": n[0], "method": method, "params": params}))
            return n[0]

        def cho(i, han_=20):
            het = time.time() + han_
            while time.time() < het:
                ws.dat_han(max(0.5, het - time.time()))
                m = json.loads(ws.nhan())
                if m.get("id") == i:
                    return m
                su_kien.append(m)
            return None
        su_kien = []
        cho(gui("Network.enable"))
        cho(gui("Page.enable"))
        cho(gui("Network.setUserAgentOverride", userAgent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                                                          "Chrome/130.0.0.0 Safari/537.36 Edg/130.0.0.0"))
        gui("Page.navigate", url=url)
        het = time.time() + han
        video, yeu_cau, thong_tin, lan_cuon = {}, set(), {}, 0
        while time.time() < het and len(video) < so:
            ws.dat_han(2.0)
            try:
                m = json.loads(ws.nhan())
            except Exception:
                m = None
            if m is None:
                pass
            else:
                su_kien.append(m)
            while su_kien:
                m = su_kien.pop(0)
                if m.get("method") == "Network.responseReceived":
                    u = (m["params"].get("response") or {}).get("url") or ""
                    if "/api/post/item_list" in u or "/api/creator/item_list" in u:
                        yeu_cau.add(m["params"]["requestId"])
                elif m.get("method") == "Network.loadingFinished" and m["params"].get("requestId") in yeu_cau:
                    rid = m["params"]["requestId"]; yeu_cau.discard(rid)
                    r = cho(gui("Network.getResponseBody", requestId=rid), 15) or {}
                    than = (r.get("result") or {}).get("body") or ""
                    if (r.get("result") or {}).get("base64Encoded"):
                        import base64 as _b64
                        than = _b64.b64decode(than).decode("utf-8", "replace")
                    try:
                        j = json.loads(than or "{}")
                    except ValueError:
                        j = {}
                    for it in j.get("itemList") or []:
                        st = it.get("stats") or {}
                        video[it.get("id")] = {"id": it.get("id"), "tieu_de": (it.get("desc") or "")[:200], "xem": st.get("playCount"),
                                               "thich": st.get("diggCount"), "binh_luan": st.get("commentCount"), "chia_se": st.get("shareCount"),
                                               "luu": st.get("collectCount"), "giay": (it.get("video") or {}).get("duration"),
                                               "ngay": time.strftime("%Y-%m-%d", time.localtime(int(it.get("createTime") or 0))) if it.get("createTime") else "",
                                               "link": f"https://www.tiktok.com/@{(it.get('author') or {}).get('uniqueId', '')}/video/{it.get('id')}"}
                elif m.get("method") == "Page.loadEventFired" and not thong_tin:
                    r = cho(gui("Runtime.evaluate", returnByValue=True, expression=(
                        "(()=>{try{const s=document.getElementById('__UNIVERSAL_DATA_FOR_REHYDRATION__');const d=JSON.parse(s.textContent);"
                        "const u=d.__DEFAULT_SCOPE__['webapp.user-detail'].userInfo;return {ten:u.user.nickname,kenh:u.user.uniqueId,"
                        "theo_doi:u.stats.followerCount,tong_like:u.stats.heartCount,so_video:u.stats.videoCount}}catch(e){return null}})()")), 15) or {}
                    thong_tin = ((r.get("result") or {}).get("result") or {}).get("value") or {"_": 1}
            if lan_cuon < 12 and time.time() > het - han + 8 + lan_cuon * 3:
                lan_cuon += 1
                gui("Runtime.evaluate", expression="window.scrollBy(0, 2400)")
        if not video:                         # API của trang trả rỗng cho trình duyệt chạy ngầm → đọc LƯỚI VIDEO đã vẽ trên trang (link + lượt xem)
            for _ in range(6):
                r = cho(gui("Runtime.evaluate", returnByValue=True, expression=(
                    "(()=>[...document.querySelectorAll('[data-e2e=\"user-post-item\"]')].map(e=>{const a=e.querySelector('a[href*=\"/video/\"],a[href*=\"/photo/\"]');"
                    "const v=e.querySelector('[data-e2e=\"video-views\"]');return {link:a?a.href:'',xem:v?v.textContent.trim():''}}))()")), 15) or {}
                luoi = ((r.get("result") or {}).get("result") or {}).get("value") or []
                if luoi:
                    for x in luoi[:so]:
                        m_ = re.search(r"/(?:video|photo)/(\d+)", x.get("link") or "")
                        if m_:
                            video[m_.group(1)] = {"id": m_.group(1), "tieu_de": "", "xem": _so_gon(x.get("xem")), "xem_chu": x.get("xem"), "thich": None,
                                                  "binh_luan": None, "chia_se": None, "luu": None, "giay": None, "ngay": _ngay_tu_id(m_.group(1)), "link": x["link"]}
                    break
                gui("Runtime.evaluate", expression="window.scrollBy(0, 1600)")
                time.sleep(2.5)
        if not thong_tin or thong_tin == {"_": 1}:     # số liệu TỔNG của kênh (trang hiện công khai): theo dõi, thích, số video
            r = cho(gui("Runtime.evaluate", returnByValue=True, expression=(
                "(()=>{const g=(k)=>{const e=document.querySelector('[data-e2e=\"'+k+'\"]');return e?e.textContent.trim():null};"
                "return {ten:g('user-title')||g('user-subtitle'),kenh:g('user-subtitle'),theo_doi:g('followers-count'),tong_like:g('likes-count'),dang_theo_doi:g('following-count')}})()")), 15) or {}
            v_ = ((r.get("result") or {}).get("result") or {}).get("value") or {}
            thong_tin = {k: (_so_gon(x) if k in ("theo_doi", "tong_like", "dang_theo_doi") and _so_gon(x) is not None else x) for k, x in v_.items() if x}
        chan = cho(gui("Runtime.evaluate", returnByValue=True, expression="!!document.querySelector('[id*=captcha],.captcha_verify_container,[class*=captcha]')"), 10) or {}
        bi_chan = bool(((chan.get("result") or {}).get("result") or {}).get("value"))
        ds = sorted(video.values(), key=lambda x: x.get("ngay") or "", reverse=True)[:so]
        tt = {k: v for k, v in thong_tin.items() if k != "_"}
        if ds and all(x.get("thich") is None for x in ds):
            tt["ghi_chu"] = "chỉ đọc được lượt xem (lưới video công khai) — thích / bình luận / chia sẻ cần ảnh chụp Analytics"
        if not ds:
            return [], dict(tt, loi=("TikTok bắt giải câu đố xác minh (captcha) với trình duyệt tự động — Studio KHÔNG vượt captcha; danh sách "
                                     "video từng bài cần ảnh chụp trang Analytics hoặc người dùng gõ số" if bi_chan else
                                     "trang TikTok không trả danh sách video (TikTok chặn tạm / kênh riêng tư / mạng)"))
        return ds, dict(tt, nguon="trình duyệt chạy ngầm")
    except Exception as e:
        return [], {"loi": f"đọc trang TikTok lỗi: {type(e).__name__}: {str(e)[:160]}"}
    finally:
        if proc:
            try:
                proc.kill()
            except Exception:
                pass
        shutil.rmtree(ho_so, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("link")
    ap.add_argument("--out", required=True)
    ap.add_argument("--so", type=int, default=30)
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    url = a.link.strip()
    if re.fullmatch(r"@?[\w.]{2,40}", url):                     # chỉ gõ @tên → coi là TikTok
        url = "https://www.tiktok.com/@" + url.lstrip("@")
    nt = _nen_tang(url)
    so = max(5, min(60, a.so))
    if nt == "youtube" and not re.search(r"/(videos|shorts|streams)/?$", url):
        url = url.rstrip("/") + "/videos"
    ds, tt = _ytdlp(url, so)
    if not ds and nt == "tiktok":
        ds, tt2 = _tiktok_trinh_duyet(url, so)
        tt = dict(tt2, loi_ytdlp=tt.get("loi")) if not ds else tt2
    os.makedirs(a.out, exist_ok=True)
    kq = {"nen_tang": nt, "link": url, "luc": time.strftime("%Y-%m-%d %H:%M"), "video": ds, **{k: v for k, v in tt.items() if v is not None}}
    with open(os.path.join(a.out, "kenh.json"), "w", encoding="utf-8") as f:
        json.dump(kq, f, ensure_ascii=False, indent=1)
    if not ds:
        print(f"KHÔNG ĐỌC ĐƯỢC KÊNH ({nt}): {tt.get('loi') or 'không có video'}" + (f" · yt-dlp: {tt.get('loi_ytdlp')}" if tt.get("loi_ytdlp") else ""))
        if any(tt.get(k) is not None for k in ("theo_doi", "tong_like", "so_video")):
            print(f"Số liệu TỔNG đọc được của kênh {tt.get('ten') or ''} (@{tt.get('kenh') or ''}): theo dõi {tt.get('theo_doi')}, tổng lượt thích {tt.get('tong_like')}"
                  + (f", đang theo dõi {tt.get('dang_theo_doi')}" if tt.get("dang_theo_doi") is not None else ""))
        print("→ Nhờ người dùng chụp màn hình trang số liệu (Analytics) hoặc gõ số liệu, rồi làm tiếp.")
        return 2
    p_csv = os.path.join(a.out, "so-lieu.csv")
    with open(p_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ngày đăng", "lượt xem", "thích", "bình luận", "chia sẻ", "lưu", "giây", "link", "tiêu đề"])
        for x in ds:
            w.writerow([x.get("ngay"), x.get("xem"), x.get("thich"), x.get("binh_luan"), x.get("chia_se"), x.get("luu"), x.get("giay"), x.get("link"), x.get("tieu_de")])
    xem = sorted(int(x["xem"]) for x in ds if isinstance(x.get("xem"), (int, float)))
    tv = xem[len(xem) // 2] if xem else None
    print(f"ĐÃ ĐỌC {len(ds)} video gần nhất của {tt.get('ten') or url} ({nt}, nguồn: {tt.get('nguon')})"
          + (f" · theo dõi {tt.get('theo_doi')}" if tt.get("theo_doi") is not None else "")
          + (f" · lượt xem trung vị {tv}" if tv is not None else ""))
    print(f"Số liệu từng video: {p_csv}")
    print(f"Toàn bộ (JSON): {os.path.join(a.out, 'kenh.json')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
