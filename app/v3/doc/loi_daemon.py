# -*- coding: utf-8 -*-
"""Tiến trình giữ Whisper trong RAM giữa các việc (nạp model large-v3-turbo mất ~45 s mỗi lần — bỏ được cho mọi việc sau).
- Tự khởi động khi doc/loi.nhan() cần; nghe 127.0.0.1:<cổng ngẫu nhiên>, ghi <du_lieu>/loi-daemon.json {port, pid, model, phien}.
- Mỗi lúc một việc. Đang bận: CÙNG việc (cùng du_an + am16) → chờ rồi lấy kết quả; RAM trống không đủ thêm một model (bên gọi gửi
  xep_hang) → xếp hàng chờ; còn lại → trả "ban" ngay để việc kia tự nạp model tại chỗ.
- 1.2.23 (F-18): không còn hạn cứng 3600 s — daemon gửi NHỊP mỗi NHIP_GIAY {"nhip", "giai_doan", "da", "tong"}; bên gọi chỉ bỏ khi
  KHÔNG có nhịp IM_TOI_DA giây (daemon chết/đơ → tắt nó) hoặc tiến độ đứng yên TIEN_DO_IM_TOI_DA giây → nhận dạng tại chỗ (không chạy
  hai Whisper cùng lúc: bên gọi đóng kết nối → daemon dừng việc đó).
- 1.2.23 (T3-05): daemon dò kết nối của bên gọi giữa các đoạn — bên gọi bị giết / bấm Dừng (kết nối đóng) → dừng nhận dạng NGAY (điểm
  dừng loi.dang.jsonl giữ lại, lần sau làm tiếp), nhả khoá. Không còn cảnh nhận dạng hộ một việc đã chết thêm 20–40 phút.
- Không việc 40 phút → tự thoát, trả RAM. Đổi model (hạng máy / cấu hình) hoặc daemon đời cũ (không có "phien") → thoát để nạp lại.
  python v3/doc/loi_daemon.py --chay        (máy tự gọi; chạy tay để thử)
"""
import os, sys, json, time, socket, threading, subprocess, select
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung

NGHI_TOI_DA = 40 * 60
HAN_CHO_SAN_SANG = 75.0
PHIEN_GIAO_THUC = 2          # 1.2.23: nhịp + huỷ theo kết nối; daemon không có "phien" (đời cũ) → bảo thoát, bật bản mới
NHIP_GIAY = 10.0             # daemon gửi nhịp mỗi ngần này giây khi đang làm / đang chờ
IM_TOI_DA = 180.0            # bên gọi: không nhận được dòng nào ngần này giây → daemon chết/đơ
TIEN_DO_IM_TOI_DA = 20 * 60  # bên gọi: (giai đoạn, tiến độ) không đổi ngần này giây → bỏ daemon, nhận dạng tại chỗ
RAM_MODEL_GB = {"tiny": 0.3, "base": 0.4, "small": 0.8, "medium": 1.6, "large-v3-turbo": 2.0, "large-v3": 3.5}   # RAM một model int8 (ước, kỹ thuật)


def _tep():
    return os.path.join(chung.duong("du_lieu"), "loi-daemon.json")


def _ten_model():
    cfg = chung.cau_hinh().get("whisper", {})
    return cfg.get("model") or chung.hang_may(ha_luong=False)["whisper"]


def _goi_socket(port, msg, han):
    """một hỏi — một đáp (ping / thoat). `nhan` dùng _goi_nhan (luồng nhịp)."""
    s = socket.create_connection(("127.0.0.1", port), timeout=5)
    try:
        s.settimeout(han)
        s.sendall((json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8"))
        buf = b""
        while not buf.endswith(b"\n"):
            d = s.recv(65536)
            if not d:
                break
            buf += d
    finally:
        s.close()
    return json.loads(buf.decode("utf-8", "replace").strip().split("\n")[-1] or "{}")


def _dang_chay():
    d = chung.doc_json(_tep(), {}) or {}
    if not d.get("port"):
        return None
    try:
        r = _goi_socket(int(d["port"]), {"lenh": "ping"}, 3)
        if r.get("ok") and r.get("model") == _ten_model() and int(r.get("phien") or 0) >= PHIEN_GIAO_THUC:
            return int(d["port"])
        if r.get("ok"):                                  # model khác / daemon đời cũ (không nhịp, không huỷ) → bảo thoát, nạp lại
            try:
                _goi_socket(int(d["port"]), {"lenh": "thoat"}, 3)
            except Exception:
                pass
    except Exception:
        pass
    return None


LOG_TOI_DA = 2 << 20        # loi-daemon.log xoay khi > 2 MB (1.2.21)


def _mo_log():
    p = os.path.join(chung.duong("du_lieu"), "loi-daemon.log")
    try:
        if os.path.isfile(p) and os.path.getsize(p) > LOG_TOI_DA:
            os.replace(p, p + ".1")
    except OSError:
        pass
    return open(p, "a", encoding="utf-8")


def _khoi_dong():
    """bật daemon — có KHOÁ tệp: nhiều việc cùng lúc chỉ một việc bật, việc kia chờ (loi-daemon.json.lock).
    1.2.21: lock cũ > 90 s (daemon trước bị giết trước khi xoá lock) → tự xoá rồi O_EXCL lại — trước: mỗi việc chờ 75 s rồi mới nạp tại chỗ."""
    khoa = _tep() + ".lock"
    try:
        if os.path.isfile(khoa):
            if time.time() - os.path.getmtime(khoa) < 90:
                return False
            try:
                os.remove(khoa)
            except OSError:
                pass
        fd = os.open(khoa, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode()); os.close(fd)
    except FileExistsError:
        return False
    except OSError:
        pass
    flags = (0x00000008 | 0x00000200 | 0x08000000) if os.name == "nt" else 0
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    if os.environ.get("HF_HOME"):
        env["HF_HOME"] = os.environ["HF_HOME"]
    log = _mo_log()
    try:
        subprocess.Popen([chung.python_nen(), os.path.abspath(__file__), "--chay"], stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))), env=env, creationflags=flags, start_new_session=(os.name != "nt"))
    finally:
        log.close()                                           # R4a: con đã giữ bản sao handle; cha không giữ loi-daemon.log mở suốt việc
    return True


def _can_xep_hang(ten_model):
    """RAM trống < 2 × RAM một model → không nạp model thứ hai tại chỗ (máy 8 GB tràn swap/treo) mà xếp hàng chờ daemon"""
    try:
        trong = float(chung.ram_trong_gb())
    except Exception:
        return False
    return trong < 2 * RAM_MODEL_GB.get(str(ten_model), 2.0)


def _tat_daemon_ket(du_an, port):
    """daemon im lặng quá IM_TOI_DA (đơ / tràn RAM) → bảo thoát; không trả lời → tắt đúng pid ghi trong loi-daemon.json (tiến trình của
    chính lõi, không đụng gì khác) để không có hai Whisper cùng giữ RAM khi bên gọi chuyển sang nhận dạng tại chỗ"""
    try:
        _goi_socket(port, {"lenh": "thoat"}, 5)
        return
    except Exception:
        pass
    d = chung.doc_json(_tep(), {}) or {}
    pid = d.get("pid")
    if not pid or int(d.get("port") or 0) != int(port):
        return
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/PID", str(int(pid))], capture_output=True, timeout=20, creationflags=0x08000000)
        else:
            os.kill(int(pid), 9)
        chung.log(du_an, f"lời: daemon nhận dạng (pid {pid}) không phản hồi → đã tắt")
    except Exception as ex:
        chung.log(du_an, f"lời: không tắt được daemon đơ (pid {pid}): {ex}")


def _goi_nhan(port, msg, du_an):
    """gửi `nhan`, đọc NHỊP tới khi có dòng kết quả. → dict kết quả | {"_im": giây} (daemon im) | {"_dung": lý do} (tiến độ đứng yên)"""
    s = socket.create_connection(("127.0.0.1", port), timeout=5)
    try:
        s.settimeout(IM_TOI_DA)
        s.sendall((json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8"))
        buf, khoa_td, luc_td, t_log = b"", None, time.time(), 0.0
        while True:
            try:
                d = s.recv(65536)
            except socket.timeout:
                return {"_im": IM_TOI_DA}
            if not d:
                return {"loi": "daemon đóng kết nối không trả kết quả"}
            buf += d
            while b"\n" in buf:
                dong, buf = buf.split(b"\n", 1)
                if not dong.strip():
                    continue
                try:
                    r = json.loads(dong.decode("utf-8", "replace"))
                except ValueError:
                    continue
                if not r.get("nhip"):
                    return r
                k = (r.get("giai_doan"), round(float(r.get("da") or 0), 1))
                if k != khoa_td:
                    khoa_td, luc_td = k, time.time()
                elif time.time() - luc_td > TIEN_DO_IM_TOI_DA:
                    return {"_dung": f"tiến độ đứng yên {TIEN_DO_IM_TOI_DA:.0f} s ở {k[0]} {k[1]}"}
                if time.time() - t_log >= 60:
                    t_log = time.time()
                    gd, da, tong = r.get("giai_doan"), float(r.get("da") or 0), float(r.get("tong") or 0)
                    chung.log(du_an, {"cho": f"lời: đang chờ daemon nhận dạng xong việc trước ({da:.0f}/{tong:.0f} s của việc đó)",
                                      "tai": f"lời: daemon đang tải model {da:.0f}/{tong:.0f} MB",
                                      "nap": "lời: daemon đang nạp model…",
                                      "luot2": "lời: daemon đang nghe lại lượt hai…"}.get(gd, f"lời: daemon đã nhận {da:.0f}/{tong:.0f} s…"))
    finally:
        try:
            s.close()
        except OSError:
            pass


def goi(du_an, am16, ngon_ngu="vi"):
    """→ "ok" (đã ghi loi.json) | "ban" | None (không có daemon / lỗi → tự nạp tại chỗ).
    1.2.23 (F-15): ngon_ngu None/"auto" = Whisper tự nhận → gửi chuỗi "auto" (JSON null bị daemon 1.2.22 còn chạy ép thành "vi" im lặng;
    "auto" thì daemon cũ báo lỗi → bên gọi nhận dạng tại chỗ, đúng ngôn ngữ)."""
    if os.environ.get("V3_LOI_TAI_CHO"):
        return None
    port = _dang_chay()
    if port is None:
        try:
            _khoi_dong()
        except Exception as ex:
            chung.log(du_an, f"lời: không bật được daemon nhận dạng ({type(ex).__name__}: {ex}) → tại chỗ")
            return None
        het = time.time() + HAN_CHO_SAN_SANG
        while time.time() < het and port is None:
            time.sleep(1.0)
            port = _dang_chay()
        if port is None:
            chung.log(du_an, f"lời: daemon nhận dạng không lên sau {HAN_CHO_SAN_SANG:.0f} s → tại chỗ")
            return None
    xep = _can_xep_hang(_ten_model())
    try:
        r = _goi_nhan(port, {"lenh": "nhan", "du_an": du_an, "am16": am16, "ngon_ngu": "auto" if ngon_ngu is None else ngon_ngu, "xep_hang": xep}, du_an)
    except Exception as ex:
        chung.log(du_an, f"lời: daemon lỗi ({type(ex).__name__}: {ex}) → nạp tại chỗ")
        return None
    if r.get("_im"):
        chung.log(du_an, f"lời: daemon im lặng {r['_im']:.0f} s (đơ/tràn RAM) → tắt nó, nhận dạng tại chỗ (làm tiếp từ điểm dừng nếu có)")
        _tat_daemon_ket(du_an, port)
        return None
    if r.get("_dung"):                                   # Whisper trong daemon kẹt trong một đoạn → tắt daemon (trả RAM), không chạy hai model
        chung.log(du_an, f"lời: daemon {r['_dung']} → tắt daemon, nhận dạng tại chỗ (làm tiếp từ điểm dừng)")
        _tat_daemon_ket(du_an, port)
        return None
    if r.get("ban"):
        return "ban"
    if r.get("ok"):
        return "ok"
    chung.log(du_an, f"lời: daemon báo lỗi {str(r.get('loi'))[:200]} → nạp tại chỗ")
    return None


def _nn_tin(msg):
    """1.2.23 (F-15): ngôn ngữ trong tin gọi → tham số _nhan_tai_cho: thiếu khoá (bên gọi cũ) / rỗng = "vi"; "auto" / null = tự nhận (None)"""
    if "ngon_ngu" not in msg:
        return "vi"
    nn = msg.get("ngon_ngu")
    if nn is None or str(nn).strip().lower() == "auto":
        return None
    return str(nn).strip() or "vi"


def _khach_con(conn):
    """kết nối bên gọi còn mở? (bên gọi bị giết / Dừng → OS đóng socket: đọc thấy EOF hoặc RST)"""
    try:
        r, _, _ = select.select([conn], [], [], 0)
        if not r:
            return True
        return bool(conn.recv(1, socket.MSG_PEEK))
    except (OSError, ValueError):
        return False


def _chay():
    from doc import loi as L
    model_ten = _ten_model()
    khoa = threading.Lock()
    cuoi = [time.time()]
    dang = {}                                                   # việc đang nhận dạng: {"du_an","am16","giai_doan","da","tong"}
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0)); srv.listen(8)
    port = srv.getsockname()[1]
    chung.ghi_json(_tep(), {"port": port, "pid": os.getpid(), "model": model_ten, "phien": PHIEN_GIAO_THUC, "luc": time.strftime("%Y-%m-%d %H:%M:%S")})
    try:
        os.remove(_tep() + ".lock")
    except OSError:
        pass
    print(f"[{time.strftime('%H:%M:%S')}] daemon lời: cổng {port}, model {model_ten}", flush=True)
    san_sang = {"ok": False}

    def nap():
        try:
            t0 = time.time(); L._nap_model(chung.cau_hinh().get("whisper", {}))
            print(f"[{time.strftime('%H:%M:%S')}] nạp model {time.time() - t0:.1f}s", flush=True)
        except Exception as ex:
            print(f"nạp model lỗi: {ex}", flush=True)
        san_sang["ok"] = True
    threading.Thread(target=nap, daemon=True).start()           # nhận kết nối NGAY (ping trả san_sang=false) → việc khác không bật thêm daemon

    def xu_ly(conn):
        khoa_gui = threading.Lock()
        mat = threading.Event()                                 # bên gọi đã mất (T3-05)
        trang = {"giai_doan": "nap", "da": 0.0, "tong": 0.0}
        xong = threading.Event()

        def gui(obj):
            with khoa_gui:
                try:
                    conn.sendall((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
                    return True
                except OSError:
                    mat.set()
                    return False

        def nhip():
            while not xong.wait(NHIP_GIAY):
                if not _khach_con(conn):
                    mat.set()
                    return
                if trang["giai_doan"] == "cho":                 # đang chờ việc trước: gửi tiến độ của việc đó
                    o = {"nhip": 1, "giai_doan": "cho", "da": dang.get("da", 0.0), "tong": dang.get("tong", 0.0)}
                elif trang["giai_doan"] == "nap" and L.TRANG_NAP.get("giai_doan") == "tai":
                    o = {"nhip": 1, "giai_doan": "tai", "da": L.TRANG_NAP.get("mb", 0.0), "tong": L.TRANG_NAP.get("tong_mb", 0.0)}
                else:
                    o = dict(trang, nhip=1)
                if not gui(o):
                    return
        try:
            conn.settimeout(60)
            buf = b""
            while not buf.endswith(b"\n"):
                d = conn.recv(65536)
                if not d:
                    break
                buf += d
            conn.settimeout(None)
            msg = json.loads(buf.decode("utf-8", "replace") or "{}")
            lenh = msg.get("lenh")
            if lenh == "ping":
                ra = {"ok": 1, "model": model_ten, "san_sang": bool(san_sang["ok"]), "phien": PHIEN_GIAO_THUC, "ban": khoa.locked(),
                      "dang": {k: dang.get(k) for k in ("giai_doan", "da", "tong")} if dang else None}
            elif lenh == "thoat":
                ra = {"ok": 1}
                gui(ra); conn.close()
                os._exit(0)
            elif lenh == "nhan":
                threading.Thread(target=nhip, daemon=True).start()
                het_ = time.time() + 120
                while not san_sang["ok"] and time.time() < het_ and not mat.is_set():
                    time.sleep(0.5)
                cung = bool(dang) and dang.get("du_an") == msg.get("du_an") and dang.get("am16") == msg.get("am16")
                co = khoa.acquire(blocking=False)
                if not co and (cung or msg.get("xep_hang")):
                    trang["giai_doan"] = "cho"                    # cùng việc (lần chạy lại) / RAM không đủ model thứ hai → chờ, không nạp thêm
                    print(f"[{time.strftime('%H:%M:%S')}] chờ việc trước ({'cùng việc' if cung else 'RAM thấp'})", flush=True)
                    while not co and not mat.is_set():
                        co = khoa.acquire(timeout=1.0)
                if not co:
                    ra = None if mat.is_set() else {"ban": 1}
                else:
                    try:
                        cuoi[0] = time.time()
                        dang.clear(); dang.update(du_an=msg["du_an"], am16=msg["am16"], giai_doan="nap", da=0.0, tong=0.0)
                        trang["giai_doan"] = "nap"

                        def _td(gd, da, tong):
                            trang.update(giai_doan=gd, da=float(da or 0), tong=float(tong or 0))
                            dang.update(giai_doan=gd, da=float(da or 0), tong=float(tong or 0))
                        p = L._nhan_tai_cho(msg["du_an"], msg["am16"], _nn_tin(msg), tien_do=_td, huy=mat.is_set)
                        ra = {"ok": 1, "ra": p}
                    except L.LoiHuy as ex:
                        print(f"[{time.strftime('%H:%M:%S')}] bên gọi đã mất → dừng nhận dạng: {ex}", flush=True)
                        ra = None
                    except Exception as ex:
                        ra = {"loi": f"{type(ex).__name__}: {ex}"}
                    finally:
                        dang.clear()
                        khoa.release(); cuoi[0] = time.time()
            else:
                ra = {"loi": "lệnh lạ"}
            xong.set()
            if ra is not None:
                gui(ra)
        except Exception as ex:
            xong.set()
            gui({"loi": f"{type(ex).__name__}: {ex}"})
        finally:
            xong.set()
            try:
                conn.close()
            except Exception:
                pass

    def canh_nghi():
        while True:
            time.sleep(30)
            if time.time() - cuoi[0] > NGHI_TOI_DA and not khoa.locked():
                print(f"[{time.strftime('%H:%M:%S')}] nghỉ quá lâu → thoát", flush=True)
                try:
                    d = chung.doc_json(_tep(), {}) or {}
                    if d.get("pid") == os.getpid():
                        os.remove(_tep())
                except Exception:
                    pass
                os._exit(0)
    threading.Thread(target=canh_nghi, daemon=True).start()
    while True:
        conn, _ = srv.accept()
        threading.Thread(target=xu_ly, args=(conn,), daemon=True).start()


if __name__ == "__main__":
    if "--chay" in sys.argv:
        _chay()
    else:
        print("cổng:", _dang_chay())
