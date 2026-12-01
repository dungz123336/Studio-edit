#!/usr/bin/env python3
"""Tạo file lịch .ics để điện thoại / Google Calendar / Outlook nhắc giờ.

Cách dùng (mỗi --viec là một lịch lặp lại):
    python tao_lich_nhac.py --out Lich-nhac.ics \
      --viec "Kịch bản hôm nay|07:00|daily|Mở Claude, vào dự án Agent Đạo Diễn, gõ: kịch bản hôm nay" \
      --viec "Khám kênh tuần|08:00|weekly:MO|Mở Claude, gõ: khám kênh tuần này"

Cách lặp:
    daily              hằng ngày
    weekdays           thứ Hai tới thứ Sáu
    weekly:T2,T5       các thứ trong tuần (T2 T3 T4 T5 T6 T7 CN, hoặc MO TU WE TH FR SA SU)
    monthly:1          ngày 1 hằng tháng (1-28)
    once:2026-12-01    một lần vào ngày đó
Giờ viết kiểu 07:00, 7:00, 7h, 6h30 đều được. Giờ Việt Nam (UTC+7).
Mẹo: đặt Tên chứa luôn câu cần gõ (ví dụ "Gõ: kịch bản hôm nay") để màn hình khoá hiện đủ.
"""
import argparse
import datetime as dt
import os
import re
import sys
import tempfile
import uuid


def output_dir():
    """Thư mục lưu file gửi người dùng: /mnt/user-data/outputs trên Claude web và app."""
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

TZ = "Asia/Ho_Chi_Minh"
DAYS = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
VN_DAYS = {"T2": "MO", "T3": "TU", "T4": "WE", "T5": "TH", "T6": "FR", "T7": "SA", "CN": "SU"}


def parse_days(arg):
    out = []
    for x in re.split(r"[,\s;/]+", arg or ""):
        x = x.strip().upper()
        if not x:
            continue
        x = VN_DAYS.get(x, x)
        if x in DAYS and x not in out:
            out.append(x)
    return out


def parse_time(s):
    m = re.match(r"^\s*(\d{1,2})\s*(?:[:hH.]\s*(\d{1,2})?)?\s*$", s or "")
    if not m:
        sys.exit(f"Giờ không hợp lệ: '{s}'. Viết kiểu 07:00, 7h hoặc 6h30.")
    hh, mm = int(m.group(1)), int(m.group(2) or 0)
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        sys.exit(f"Giờ không hợp lệ: '{s}'.")
    return hh, mm


def esc(s):
    return str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def fold(line):
    """Gập dòng dài theo chuẩn iCalendar (tối đa 75 byte mỗi dòng)."""
    b = line.encode("utf-8")
    if len(b) <= 75:
        return line
    parts, cur = [], b""
    for ch in line:
        cb = ch.encode("utf-8")
        limit = 75 if not parts else 74
        if len(cur) + len(cb) > limit:
            parts.append(cur.decode("utf-8"))
            cur = b""
        cur += cb
    parts.append(cur.decode("utf-8"))
    return "\r\n ".join(parts)


def first_date(rule, hh, mm, now):
    today = now.date()
    at = dt.time(hh, mm)
    kind, _, arg = rule.partition(":")
    cands = [today + dt.timedelta(days=i) for i in range(0, 32)]
    if kind == "once":
        return dt.date.fromisoformat(arg)
    for d in cands:
        if d == today and now.time() >= at:
            continue
        if kind == "daily":
            return d
        if kind == "weekdays" and d.weekday() < 5:
            return d
        if kind == "weekly" and DAYS[d.weekday()] in parse_days(arg):
            return d
        if kind == "monthly" and d.day == int(arg or 1):
            return d
    return today + dt.timedelta(days=1)


def rrule(rule):
    kind, _, arg = rule.partition(":")
    if kind == "daily":
        return "RRULE:FREQ=DAILY"
    if kind == "weekdays":
        return "RRULE:FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"
    if kind == "weekly":
        days = parse_days(arg)
        if not days:
            sys.exit(f"Không hiểu các thứ trong '{rule}'. Viết kiểu weekly:T2,T5 hoặc weekly:MO,TH.")
        return "RRULE:FREQ=WEEKLY;BYDAY=" + ",".join(days)
    if kind == "monthly":
        try:
            day = max(1, min(28, int(arg or 1)))
        except ValueError:
            sys.exit(f"Ngày trong tháng không hợp lệ: '{rule}'. Viết kiểu monthly:1.")
        return f"RRULE:FREQ=MONTHLY;BYMONTHDAY={day}"
    if kind == "once":
        return None
    sys.exit(f"Cách lặp không hợp lệ: '{rule}'. Dùng daily, weekdays, weekly:T2,T5, monthly:1 hoặc once:YYYY-MM-DD.")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Tạo file lịch nhắc .ics")
    ap.add_argument("--out", help="file .ics xuất ra (bỏ trống thì lưu vào thư mục đầu ra)")
    ap.add_argument("--viec", action="append", required=True,
                    help='"Tên|HH:MM|cách lặp|nội dung nhắc"')
    ap.add_argument("--phut", type=int, default=15, help="độ dài sự kiện (phút)")
    a = ap.parse_args()

    utc = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    now = utc + dt.timedelta(hours=7)
    stamp = utc.strftime("%Y%m%dT%H%M%SZ")
    L = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//GenOS//Agent Dao Dien GenOS//VI",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:Agent Đạo Diễn GenOS", f"X-WR-TIMEZONE:{TZ}",
        "BEGIN:VTIMEZONE", f"TZID:{TZ}", "BEGIN:STANDARD", "DTSTART:19700101T000000",
        "TZOFFSETFROM:+0700", "TZOFFSETTO:+0700", "TZNAME:ICT", "END:STANDARD", "END:VTIMEZONE",
    ]
    made = []
    for spec in a.viec:
        parts = [p.strip() for p in spec.split("|")]
        if len(parts) < 3:
            sys.exit(f"Sai định dạng --viec: {spec}")
        name, hhmm, rule = parts[0], parts[1], parts[2].strip().lower()
        note = parts[3] if len(parts) > 3 else name
        hh, mm = parse_time(hhmm)
        hhmm = f"{hh:02d}:{mm:02d}"
        rrule(rule)  # kiểm tra cách lặp trước, báo lỗi tiếng Việt nếu sai
        if rule.startswith("weekly:"):
            rule = "weekly:" + ",".join(parse_days(rule.split(":", 1)[1]))
        try:
            d0 = first_date(rule, hh, mm, now)
        except ValueError:
            sys.exit(f"Ngày không hợp lệ trong '{parts[2]}'. Viết kiểu once:2026-12-01.")
        start = dt.datetime.combine(d0, dt.time(hh, mm))
        end = start + dt.timedelta(minutes=a.phut)
        L += [
            "BEGIN:VEVENT", f"UID:{uuid.uuid4()}@agent-dao-dien-genos", f"DTSTAMP:{stamp}",
            f"DTSTART;TZID={TZ}:{start.strftime('%Y%m%dT%H%M%S')}",
            f"DTEND;TZID={TZ}:{end.strftime('%Y%m%dT%H%M%S')}",
            f"SUMMARY:{esc('Agent Đạo Diễn · ' + name)}", f"DESCRIPTION:{esc(note)}",
        ]
        rr = rrule(rule)
        if rr:
            L.append(rr)
        L += ["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{esc(note)}", "TRIGGER:PT0M", "END:VALARM", "END:VEVENT"]
        made.append(f"- {name}: {hhmm}, {rule}, bắt đầu {d0.strftime('%d/%m/%Y')}")
    L.append("END:VCALENDAR")
    out = a.out
    if not out or os.path.isdir(out):
        out = os.path.join(out or output_dir(), "Lich-nhac-Agent-Dao-Dien.ics")
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="") as fh:
        fh.write("\r\n".join(fold(x) for x in L) + "\r\n")
    print("Đã tạo file lịch:", os.path.abspath(out))
    print("\n".join(made))


if __name__ == "__main__":
    main()
