# -*- coding: utf-8 -*-
"""Máy chủ KHO (Studio tự bật, cổng 4789; chạy tay mặc định 4801): /api/kho/* → kho/api.py, còn lại tĩnh từ v3/web-kho/.
    python kho/server_thu.py [cổng] [-q]
Mở: http://127.0.0.1:4801/kho.html
1.2.21: ghi PID + cổng vào <kho_chi_muc>/server_thu.pid (dòng 1 = pid, dòng 2 = cổng) để Studio tắt được khi tắt/cập nhật; xoá khi thoát.
1.2.23 (K-01): chỉ phục vụ trình duyệt/tiến trình TRÊN MÁY NÀY —
    · Host phải là 127.0.0.1|localhost|[::1]:<cổng> (chặn DNS-rebinding đọc /api/kho/ds, tải tệp kho);
    · /api/kho/* từ trang web lạ (Origin không phải máy này, hoặc Sec-Fetch-Site: cross-site) → 403;
    · đường có TÁC DỤNG PHỤ (lập chỉ mục, gắn nghĩa AI tốn lượt Claude, gói kho video ghi vào dự án, sinh/ép xem trước) cần THẺ ngẫu nhiên
      `the=<thẻ>` (hoặc header X-Kho-The) — thẻ tạo mỗi lần bật máy chủ, chỉ trang kho cùng origin đọc được qua /kho-the (không CORS);
      `<img src=…/api/kho/gan-nghia>` từ trang lạ (trình duyệt cũ không gửi Sec-Fetch-*) vẫn bị chặn vì không có thẻ;
    · ngân sách gắn nghĩa kẹp ≤ TRAN_NGAN_SACH USD mỗi lần chạy; trang HTML chỉ được nhúng (iframe) bởi trang trên máy này.
    EventSource chỉ gửi GET nên dùng thẻ trong query thay vì bắt POST (thẻ bí mật = chống CSRF đúng chuẩn)."""
import os, sys, json, threading, types, secrets, hmac
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit, unquote, parse_qsl, urlencode
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung
from kho import api

CONG = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 4801
TINH = os.path.join(chung.APP, "web-kho")          # giao diện kho (nhúng vào khung Kho của Studio)
THE = secrets.token_urlsafe(24)                    # K-01: thẻ chống trang lạ gọi đường có tác dụng phụ — đổi mỗi lần bật máy chủ
TRAN_NGAN_SACH = 20.0                              # K-01/K-19: trần USD cho MỘT lần gắn nghĩa AI (an toàn, không phải gu) — bấm lại để tiếp
_MAY_NAY = ("127.0.0.1", "localhost", "::1")


def _host_hop_le(host):
    """Host header (khi có) phải trỏ đúng máy chủ này trên máy này — trang lạ dùng DNS-rebinding gửi Host là tên miền của nó"""
    if not host:
        return True                                # HTTP/1.0 không gửi Host — trình duyệt luôn gửi, nên không mở lỗ
    return host.strip().lower() in (f"127.0.0.1:{CONG}", f"localhost:{CONG}", f"[::1]:{CONG}")


def _origin_may_nay(origin):
    """Origin là một trang trên chính máy này (Studio 127.0.0.1:<cổng Studio>, chính trang kho, localhost) — 'null'/tên miền khác → False"""
    try:
        u = urlsplit(origin or "")
        return u.scheme in ("http", "https") and (u.hostname or "") in _MAY_NAY
    except ValueError:
        return False


def can_the(duong, q):
    """đường /api/kho/* có tác dụng phụ (tốn lượt Claude, ghi tệp, chiếm CPU dài) → cần thẻ"""
    d = duong.rstrip("/")
    if d in ("/api/kho/lap", "/api/kho/gan-nghia", "/api/kho/goi-video", "/api/kho/hieu-ung"):
        return True
    return d == "/api/kho/xem-truoc" and q.get("ep") in ("1", "true")


def kiem_yeu_cau(duong, query, headers):
    """→ None nếu cho qua, hoặc (mã, câu lỗi tiếng Việt). headers: dict-like (.get). Tách riêng để kiểm thử không cần mở cổng."""
    if not _host_hop_le(headers.get("Host")):
        return 403, "Máy chủ kho chỉ nhận yêu cầu tới 127.0.0.1/localhost của máy này (Host lạ — có thể là trang web dùng DNS-rebinding)."
    if not (duong.startswith("/api/kho/") or duong.rstrip("/") == "/kho-the"):
        return None                                # tệp tĩnh của giao diện kho
    origin = headers.get("Origin")
    if origin and not _origin_may_nay(origin):
        return 403, f"Trang {origin[:80]} không được gọi máy chủ kho của Studio."
    if (headers.get("Sec-Fetch-Site") or "").lower() == "cross-site" and not _origin_may_nay(origin):
        return 403, "Yêu cầu tới kho đến từ một trang web khác (cross-site) — đã chặn."
    q = dict(parse_qsl(query or "", keep_blank_values=True))
    if duong.startswith("/api/kho/") and can_the(duong, q):
        the = q.get("the") or headers.get("X-Kho-The") or ""
        if not the or not hmac.compare_digest(str(the), THE):
            return 403, ("Thiếu hoặc sai thẻ kho — tải lại trang kho (máy chủ kho vừa khởi động lại?). "
                         "Đường này có tác dụng phụ nên chỉ trang kho của Studio được gọi.")
    return None


def kep_query(duong, query):
    """chuẩn tham số trước khi chuyển cho api: bỏ `the` (không phải tham số api); gắn nghĩa: ngan_sach kẹp (0, TRAN_NGAN_SACH], sai → bỏ"""
    ds = [(k, v) for k, v in parse_qsl(query or "", keep_blank_values=True) if k != "the"]
    if duong.rstrip("/") == "/api/kho/gan-nghia":
        ra = []
        for k, v in ds:
            if k == "ngan_sach":
                try:
                    x = float(v)
                except ValueError:
                    continue
                if not (x > 0):                    # NaN / âm / 0 → bỏ, api dùng mặc định của nó
                    continue
                v = f"{min(x, TRAN_NGAN_SACH):.2f}"
            ra.append((k, v))
        ds = ra
    return urlencode(ds)


def duong_pid():
    return os.path.join(chung.duong("kho_chi_muc"), f"server_thu-{CONG}.pid")   # 1.2.21 (R1): tệp pid THEO CỔNG — hai Studio/kho khác cổng không giết nhau


def ghi_pid():
    p = duong_pid()
    try:
        tmp = p + f".{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(f"{os.getpid()}\n{CONG}\n")
        os.replace(tmp, p)
    except OSError:
        pass


def xoa_pid():
    p = duong_pid()
    try:
        with open(p, "r", encoding="utf-8") as f:
            cua_toi = f.readline().strip() == str(os.getpid())
        if cua_toi:                                # R3 1.2.21: xoá SAU khi đóng tệp (Windows: xoá tệp đang mở → WinError 32, tệp pid không bao giờ được xoá)
            os.remove(p)
    except OSError:
        pass


def _lenh_cua_pid(pid):
    """dòng lệnh của tiến trình pid ("" nếu không đọc được) — R3 1.2.21"""
    import subprocess
    try:
        if os.name == "nt":
            r = subprocess.run(["powershell", "-NoProfile", "-Command",
                                f"(Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}').CommandLine"],
                               capture_output=True, text=True, timeout=20, creationflags=getattr(chung, "_NO_WINDOW", 0))
        else:
            r = subprocess.run(["ps", "-o", "command=", "-p", str(int(pid))], capture_output=True, text=True, timeout=10)
        return (r.stdout or "").strip()
    except Exception:
        return ""


def _la_server_thu(pid):
    return "server_thu" in _lenh_cua_pid(pid)


def _pid_song(pid):
    """còn sống? (Windows: os.kill(pid, 0) là TerminateProcess — không dùng)"""
    if os.name == "nt":
        import subprocess
        try:
            r = subprocess.run(["tasklist", "/FI", f"PID eq {int(pid)}", "/NH", "/FO", "CSV"], capture_output=True, text=True, timeout=10,
                               creationflags=getattr(chung, "_NO_WINDOW", 0))
            return f'"{int(pid)}"' in (r.stdout or "")
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def tat_ban_cu():
    """bản server_thu cũ còn chạy (pid trong tệp, bị bỏ rơi khi Studio cập nhật/tắt cứng) → tắt trước khi mở cổng.
    Windows cho 2 tiến trình cùng bind 1 cổng (SO_REUSEADDR) → request đi vào bản CŨ chạy mã cũ, nên phải tắt thật."""
    p = duong_pid()
    try:
        with open(p, "r", encoding="utf-8") as f:
            pid = int(f.readline().strip() or 0)
    except (OSError, ValueError):
        return
    if not pid or pid == os.getpid():
        return
    if not _la_server_thu(pid):                 # R3 1.2.21: tệp pid cũ (kill cứng) → pid có thể đã thuộc tiến trình KHÁC → không giết bừa
        try:
            os.remove(p)
        except OSError:
            pass
        return
    try:
        import signal as _sg
        os.kill(pid, getattr(_sg, "SIGTERM", 15))
        import time as _t
        for _ in range(30):
            if not _pid_song(pid):
                break
            _t.sleep(0.1)
        sys.stderr.write(f"(server_thu: đã tắt bản cũ pid {pid})\n")
    except OSError:
        pass
    try:
        os.remove(p)
    except OSError:
        pass


class _Sv(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"      # Windows: không cho bind chồng cổng đang có chủ khác → lỗi rõ thay vì chạy mà không nhận request


class Xl(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def handle(self):
        try:
            super().handle()
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError, TimeoutError):
            pass

    def log_message(self, fmt, *a):
        if "-q" not in sys.argv:
            sys.stderr.write("%s %s\n" % (self.command, self.path[:120]))

    def _gui(self, status, mime, body, hdr=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        hdr = dict(hdr or {})
        if isinstance(body, (bytes, bytearray)):
            hdr.setdefault("Content-Length", str(len(body)))
        elif "Content-Length" not in hdr:
            hdr["Connection"] = "close"
        for k, v in hdr.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            if isinstance(body, (bytes, bytearray)):
                self.wfile.write(body)
            else:
                for khuc in body:
                    self.wfile.write(khuc)
                    self.wfile.flush()
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            pass
        if "Connection" in hdr:
            self.close_connection = True

    def do_HEAD(self):
        self.do_GET()

    def do_POST(self):
        try:                                       # K-01: đọc bỏ thân POST (kết nối keep-alive không lệch), rồi kiểm như GET
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        if n > 1_000_000:
            self.close_connection = True
            return self._gui(413, "application/json; charset=utf-8",
                             json.dumps({"loi": "thân yêu cầu quá lớn"}, ensure_ascii=False).encode("utf-8"))
        if n > 0:
            self.rfile.read(n)
        self.do_GET()

    def _tu_choi(self, ma, cau):
        sys.stderr.write(f"(kho: từ chối {self.command} {self.path[:100]} — {cau})\n")
        return self._gui(ma, "application/json; charset=utf-8", json.dumps({"loi": cau, "can_the": True}, ensure_ascii=False).encode("utf-8"),
                         {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})

    def do_GET(self):
        u = urlsplit(self.path)
        chan = kiem_yeu_cau(u.path, u.query, self.headers)
        if chan:
            return self._tu_choi(*chan)
        if u.path.rstrip("/") == "/kho-the":       # K-01: thẻ cho trang kho (cùng origin; không CORS → trang lạ không đọc được)
            sfs = (self.headers.get("Sec-Fetch-Site") or "").lower()
            if sfs and sfs not in ("same-origin", "none"):
                return self._tu_choi(403, "Thẻ kho chỉ cấp cho chính trang kho.")
            return self._gui(200, "application/json; charset=utf-8",
                             json.dumps({"the": THE, "tran_ngan_sach": TRAN_NGAN_SACH}).encode("utf-8"),
                             {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})
        if u.path.rstrip("/") == "/api/kho/nghe-trang-thai":   # K-03/T4-16: trạng thái mô hình nghe (CLAP) cho tab Kho — chỉ đọc
            try:
                from kho import clap_chi_muc as _CM
                tt = _CM.trang_thai()
            except Exception as ex:
                tt = {"co_mo_hinh": False, "cau": f"Không đọc được trạng thái mô hình nghe: {type(ex).__name__}: {ex}"}
            return self._gui(200, "application/json; charset=utf-8", json.dumps(tt, ensure_ascii=False).encode("utf-8"),
                             {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})
        if u.path.startswith("/api/kho/"):
            st, mime, body, hdr = api.xu_ly_day_du(u.path, kep_query(u.path, u.query), {"Range": self.headers.get("Range")})
            hdr = dict(hdr or {})
            hdr.setdefault("X-Content-Type-Options", "nosniff")
            return self._gui(st, mime, body, hdr)
        p = unquote(u.path).lstrip("/") or "kho.html"
        p = os.path.normpath(os.path.join(TINH, p))
        if not p.startswith(os.path.normpath(TINH)) or not os.path.isfile(p):
            return self._gui(404, "text/plain; charset=utf-8", "không có".encode("utf-8"))
        with open(p, "rb") as f:
            body = f.read()
        return self._gui(200, api._mime(p) if not p.endswith((".html", ".js", ".css")) else
                         {"html": "text/html; charset=utf-8", "js": "text/javascript; charset=utf-8", "css": "text/css; charset=utf-8"}[p.rsplit(".", 1)[1]],
                         body, {"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff",
                                # K-01: chỉ trang trên máy này được nhúng trang kho (chống trang lạ nhúng iframe rồi lừa bấm)
                                "Content-Security-Policy": "frame-ancestors 'self' http://127.0.0.1:* http://localhost:* http://[::1]:*"})


if __name__ == "__main__":
    import atexit, signal
    tat_ban_cu()
    try:
        sv = _Sv(("127.0.0.1", CONG), Xl)
    except OSError as ex:
        print(f"Kho thử: không mở được cổng {CONG} ({ex}) — cổng đang bị tiến trình khác giữ", flush=True)
        sys.exit(1)
    sv.daemon_threads = True
    ghi_pid()
    atexit.register(xoa_pid)
    for _sig in (getattr(signal, "SIGTERM", None), getattr(signal, "SIGBREAK", None)):
        if _sig is not None:
            try:
                signal.signal(_sig, lambda *_: sys.exit(0))
            except (ValueError, OSError):
                pass
    print(f"Kho thử: http://127.0.0.1:{CONG}/kho.html  (tĩnh: {TINH}; pid {os.getpid()} → {duong_pid()})", flush=True)
    try:
        sv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        xoa_pid()
