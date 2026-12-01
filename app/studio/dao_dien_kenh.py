# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.3.0 — ĐẠO DIỄN KÊNH: đưa gói «Agent Đạo Diễn GenOS» (app/dao-dien/) vào từng hồ sơ kênh.

- Mỗi thẻ việc ở đầu màn Hồ sơ → MỘT việc mới `loai = "dao_dien"` của hồ sơ đó. Việc loại này KHÔNG đi quy trình dựng:
  động cơ (dong_co) không bật chế độ đạo diễn dựng 1.3 / luồng một lần, thay lời dặn dựng bằng `loi_dau()` ở đây,
  cho thêm WebSearch + WebFetch, không tự nhắc «làm tiếp tới khi giao».
- BỘ NÃO ĐẠO DIỄN của kênh: `nao/ca-nhan/<hồ sơ>/BO-NAO-DAO-DIEN.md` (khung `dao-dien/assets/mau-bo-nao.md`) — AI đọc và tự ghi.
- Kết quả (kịch bản, thẻ, kế hoạch) trả thẳng trong đoạn chat của việc; ảnh thẻ / tệp dài lưu ở `<dữ liệu Studio>/dao-dien/<mã việc>/`.
- Bảng VIEC là nguồn duy nhất cho cả giao diện (GET /api/ho-so/<hs>/dao-dien) lẫn lời giao việc cho AI.
"""
import os, re, threading, time

import du_lieu as D

LOAI = "dao_dien"
TEN_BO_NAO = "BO-NAO-DAO-DIEN.md"
GOI = "dao-dien"                                  # thư mục gói skill, tính từ thư mục app (cwd của Claude)
CONG_CU_THEM = "WebSearch,WebFetch"               # ngoài bộ công cụ thường của Studio: tìm kênh / tin ngành / đọc trang kênh
# 1.4.0 (rà soát C1): bộ công cụ CÓ của việc Đạo diễn (`--tools`) — quyền DÙNG thì siết riêng ở quyen_cong_cu()
CONG_CU_DD = "Bash,Read,Write,Edit,Glob,Grep,TodoWrite," + CONG_CU_THEM
# script của gói Đạo diễn AI được chạy (lời dặn gọi 3 script đầu; SKILL.md bảo chạy kiem_tra.py khi script lỗi). lay_phieu.py: không
# dùng trong Studio (phiếu Word tải ở góc «Bộ não của kênh»).
SCRIPT_DD = ("doc_video.py", "ve_the.py", "tao_lich_nhac.py", "kiem_tra.py", "doc_kenh.py", "tim_mau.py")   # 1.4.2: doc_kenh.py — số liệu kênh qua yt-dlp
# tệp AI của Đạo diễn KHÔNG được đọc (khoá API, thẻ bản quyền / người bán, cấu hình có khoá) — trang web lạ có thể chèn lệnh đòi đọc
CAM_DOC_APP = ("cau-hinh.json", "cau-hinh.json.bak", "NGUOI-BAN", ".nguoi-ban.json", ".ban-quyen.json", ".dieu-khoan.json",
               "nao/ca-nhan/*/cau-hinh.json", ".venv/**")


def _mau_duong(p, goc_app):
    """đường tuyệt đối → mẫu đường của luật quyền Claude Code: trong thư mục app → tương đối (tính từ cwd); dưới thư mục nhà → `~/…`;
    còn lại → `//<ổ>/…` (gốc hệ tệp, dạng POSIX). Dấu \\ đổi thành /."""
    a = os.path.normpath(os.path.abspath(p))
    g = os.path.normpath(os.path.abspath(goc_app))
    if os.path.normcase(a) == os.path.normcase(g) or os.path.normcase(a).startswith(os.path.normcase(g) + os.sep):
        return os.path.relpath(a, g).replace("\\", "/")
    nha = os.path.normpath(os.path.expanduser("~"))
    if os.path.normcase(a).startswith(os.path.normcase(nha) + os.sep):
        return "~/" + os.path.relpath(a, nha).replace("\\", "/")
    x = a.replace("\\", "/")
    if re.match(r"^[A-Za-z]:/", x):
        x = "/" + x[0].lower() + x[2:]
    return "/" + x


_LOI_SKILL = {}


def loi_skill_cot_loi():
    """1.4.2 (3.7 — mỗi thẻ Đạo diễn mở phiên đã tốn 32–34 nghìn token vì AI Read cả SKILL.md 16,7 KB): 4 mục cốt lõi của SKILL.md chép vào
    lời dặn (đọc tệp gốc lúc chạy — không sao chép cứng, skill cập nhật là theo). Thiếu tệp → chuỗi rỗng (AI tự đọc SKILL.md như cũ)."""
    p = os.path.join(D.SKILL, GOI, "SKILL.md")
    try:
        m = os.path.getmtime(p)
        if _LOI_SKILL.get("m") == m:
            return _LOI_SKILL["s"]
        s = open(p, encoding="utf-8").read()
    except OSError:
        return ""
    giu = ("Cách nói chuyện", "Bản đồ việc", "Những nguyên tắc làm nghề", "Giới hạn")
    phan = re.split(r"(?m)^## ", s)
    ra = "\n".join("### " + x.strip() for x in phan[1:] if x.startswith(giu))
    _LOI_SKILL.update(m=m, s=("── CỐT LÕI SKILL (chép từ SKILL.md) ──\n" + ra) if ra else "")
    return _LOI_SKILL["s"]


def quyen_cong_cu(ho_so, vid, py=None, goc_app=None, data=None):
    """1.4.0 (rà soát C1) → (cho, cam): danh sách cho `--allowedTools` và phần THÊM cho `--disallowedTools` của việc Đạo diễn.
    Chế độ `-p` từ chối mọi lệnh không nằm trong `cho`, nên:
      · Bash CHỈ chạy đúng các script SCRIPT_DD bằng python của Studio (không Bash trần, không curl / lệnh tự viết);
      · Write / Edit CHỈ vào Bộ não Đạo diễn của ĐÚNG hồ sơ này và thư mục kết quả của ĐÚNG việc này;
      · Read / Glob / Grep / WebSearch / WebFetch tự do, trừ CAM_DOC_APP và cai-dat.json của dữ liệu Studio (có khoá API)."""
    goc_app = goc_app or D.SKILL
    data = data or D.DATA
    py = (py or D.py_skill()).replace("\\", "/")
    py_ngc = py.replace("/", "\\")
    cho = ["Read", "Glob", "Grep", "TodoWrite", "WebSearch", "WebFetch"]
    for sc in SCRIPT_DD:
        for py_ in dict.fromkeys((py, py_ngc)):
            for goi in (GOI, "./" + GOI):
                cho.append(f'Bash("{py_}" {goi}/scripts/{sc}:*)')
    bn = _mau_duong(os.path.join(goc_app, "nao", "ca-nhan", ho_so, TEN_BO_NAO), goc_app)     # = p_bo_nao(ho_so) khi goc_app = D.SKILL
    ra = _mau_duong(os.path.join(data, "dao-dien", vid), goc_app)                              # = thu_ra(vid) khi data = D.DATA
    cho += [f"Write({bn})", f"Edit({bn})", f"Write({ra}/**)", f"Edit({ra}/**)"]
    cam = [f"{cc}({x})" for x in CAM_DOC_APP for cc in ("Read", "Edit", "Write")]
    cd = _mau_duong(os.path.join(data, "cai-dat.json"), goc_app)
    cam += [f"{cc}({cd})" for cc in ("Read", "Edit", "Write")] + [f"Read({cd}.bak)", f"Read({cd}.tmp)"]
    # 1.4.2 (L10-3/L07-11): khoá giọng nói của Studio, đăng nhập Claude, khoá SSH/đám mây, hồ sơ trình duyệt (cookie) — trang web lạ
    # (Tin ngành, Khám kênh) chèn lệnh đòi đọc thì Claude Code tự từ chối
    for x in ("giong-noi.json", "giong-noi.json.bak", "giong-noi.json.tmp"):
        cam += [f"{cc}({_mau_duong(os.path.join(data, x), goc_app)})" for cc in ("Read", "Edit", "Write")]
    for x in ("~/.claude/**", "~/.claude.json", "~/.ssh/**", "~/.aws/**", "~/.config/**", "~/AppData/**", "~/Library/**",
              "~/.gitconfig", "~/.git-credentials", "~/.netrc"):
        cam += [f"{cc}({x})" for cc in ("Read", "Edit", "Write")]
    return cho, cam
DAU_TIEP = "[TIẾP]"                               # khối lựa chọn cuối tin → giao diện hiện thành nút bấm
DAU_ANH = "[ẢNH THẺ]"                             # dòng đường dẫn ảnh thẻ → giao diện hiện thành ảnh

DUOI_VIDEO = (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".mts", ".insv")
DUOI_ANH = (".png", ".jpg", ".jpeg", ".webp", ".heic", ".bmp", ".gif")
DUOI_TL = (".xlsx", ".xlsm", ".xls", ".docx", ".pptx", ".csv", ".tsv", ".txt", ".md", ".srt", ".vtt", ".rtf", ".pdf")

NHOM = [
    {"ma": "y_tuong", "ten": "Lên ý tưởng"},
    {"ma": "quay_dung", "ten": "Quay và dựng"},
    {"ma": "truoc_dang", "ten": "Trước khi đăng"},
    {"ma": "sau_dang", "ten": "Sau khi đăng"},
    {"ma": "chien_luoc", "ten": "Chiến lược"},
]


# GenOS 1.3.x — khu Đạo diễn chia theo HƯỚNG LÀM VIỆC (tab). Mỗi (hồ sơ, tab) có MỘT đoạn chat liên tục (việc có `dd_tab`):
# bấm tab = làm việc theo hướng đó; tin gõ tự do / tệp thả vào được AI hiểu theo hướng của tab. `viec` = các gợi ý bấm nhanh trong tab.
TAB = [
    {"ma": "y_tuong", "ten": "Lên ý tưởng", "mo_ta": "Kịch bản, ý tưởng quay, kênh và video mẫu để học",
     "dan": "nghĩ nội dung để quay: kịch bản hôm nay, ý tưởng theo sản phẩm / dịp, quay ngay tại chỗ, tìm kênh và video mẫu.",
     "viec": ["kich_ban", "quay_ngay", "tim_mau"]},
    {"ma": "quay_dung", "ten": "Quay và dựng", "mo_ta": "Hướng dẫn quay, hướng edit, chấm điểm, caption",
     "dan": "từ lúc cầm máy tới lúc bấm đăng: hướng dẫn quay theo video mẫu, xem video thô và đưa hướng edit + câu lệnh Studio, "
            "chấm điểm và soát vi phạm trước khi đăng, viết caption / tiêu đề / hashtag.",
     "viec": ["huong_dan_quay", "video_tho", "cham_diem", "caption"]},
    {"ma": "bao_cao", "ten": "Báo cáo kênh", "mo_ta": "Đọc số liệu tuần, khám sức khoẻ kênh",
     "dan": "nhìn lại kênh bằng số liệu: đọc ảnh chụp mục Phân tích, so với tuần trước, khám kênh theo tiêu chí, ra việc phải sửa.",
     "viec": ["so_lieu", "kham_kenh"]},
    {"ma": "chien_luoc", "ten": "Lên chiến lược", "mo_ta": "Định vị, mảng nội dung, lộ trình 90 ngày",
     "dan": "định hướng dài hạn của kênh: định vị, chân dung khách, mảng nội dung, tần suất vừa sức, mốc chỉ số, lộ trình 90 ngày.",
     "viec": ["chien_luoc"]},
    {"ma": "tro_ly", "ten": "Trợ lý đạo diễn", "mo_ta": "Tin ngành và xu hướng, nhắc lịch đăng và lịch làm việc",
     "dan": "việc đều đặn hằng ngày của người làm kênh: bản tin ngành và xu hướng đáng quay, chốt lịch đăng, lịch làm việc, tạo lịch nhắc.",
     "viec": ["tin_nganh", "tu_dong"]},
]


def _t(ma, nhan, kieu="dai", **kv):
    return dict(ma=ma, nhan=nhan, kieu=kieu, **kv)


NEN_TANG = ["TikTok", "Facebook Reels", "YouTube Shorts", "Instagram Reels"]

# kieu: dai (nhiều dòng) · chu (một dòng) · link · tep (hộp chọn tệp của máy; chon = video | anh | tai_lieu) · chon (nhiều lựa chọn)
VIEC = {
    "kich_ban": {
        "nhom": "y_tuong", "ten": "Kịch bản hôm nay", "mo_ta": "Một kịch bản quay được ngay, đúng mảng nội dung của ngày.",
        "meo": "Em chọn mảng theo lịch trong Bộ não, tránh trùng video gần đây, có xét dịp lễ và mùa vụ sắp tới. "
               "Muốn nói về một sản phẩm hay chủ đề cụ thể thì ghi vào ô, để trống là em tự chọn.",
        "doc": ["07-kich-ban-y-tuong.md", "08-cham-diem-vi-pham.md"],
        "truong": [_t("chu_de", "Chủ đề hoặc sản phẩm muốn nói (không bắt buộc)", goi_y="Để trống: em chọn theo lịch mảng của kênh")],
        "giao": "Viết KỊCH BẢN HÔM NAY theo mục 1 và 2 của file 07 (tự soát vi phạm theo file 08, không cần ghi ra là đã soát).",
    },
    "quay_ngay": {
        "nhom": "y_tuong", "ten": "Quay ngay tại chỗ", "mo_ta": "Đang ở ngoài, cần video quay xong trong vài phút.",
        "meo": "Ghi anh chị đang ở đâu, trước mặt có gì, có bao nhiêu phút. Kèm một ảnh chụp chỗ đang đứng thì em chỉ góc quay sát hơn. "
               "Kết quả gọn trong một màn hình: mở đầu, 3–5 cảnh, lời kết, caption.",
        "doc": ["13-quay-ngay-dien-thoai.md"],
        "truong": [_t("o_dau", "Đang ở đâu, quanh đó có gì", bat_buoc=True, goi_y="Ví dụ: đang ở xưởng, thợ đang đóng hàng, có 10 phút"),
                   _t("anh", "Ảnh chụp nơi đang đứng (không bắt buộc)", "tep", chon="anh")],
        "giao": "Làm theo mục «Quay ngay» của file 13: MỘT kịch bản quay ngay, gọn, không hỏi trước.",
    },
    "tim_mau": {
        "nhom": "y_tuong", "ten": "Tìm kênh, video mẫu", "mo_ta": "Mô tả kiểu kênh muốn học, em tìm kênh và từ khoá.",
        "meo": "Em tìm video mẫu THẬT trên YouTube / Shorts (kèm link và lượt xem); TikTok và Facebook không cho máy tìm, nên phần đó em "
               "đưa tên kênh tìm được kèm nguồn và bộ từ khoá để anh chị gõ trong ứng dụng. Em chỉ đưa link có thật.",
        "doc": ["06-tim-kenh-video.md"],
        "truong": [_t("mo_ta", "Muốn tìm kênh hoặc video kiểu gì", bat_buoc=True,
                      goi_y="Ví dụ: kênh chủ xưởng gỗ kể chuyện nghề, giọng mộc, quay bằng điện thoại")],
        "giao": "Tìm kênh / video mẫu theo mô tả, làm đúng file 06. Bước đầu: chạy `tim_mau.py` (lệnh ở lời dặn) với 2–3 bộ từ khoá → video mẫu "
                "thật trên YouTube/Shorts kèm lượt xem; rồi WebSearch cho kênh TikTok/Facebook. Chỉ đưa link có trong kết quả.",
    },
    "tin_nganh": {
        "nhom": "y_tuong", "ten": "Tin ngành, xu hướng", "mo_ta": "Điều đang được quan tâm 48 giờ qua, đáng quay sớm.",
        "meo": "Em tìm tin ngành, chuyện khách đang bàn và kiểu video đang nổi, lọc theo khách của kênh, mỗi tin kèm nguồn và một góc quay. "
               "Tin chưa kiểm chứng em bỏ.",
        "doc": ["12-tin-nganh-xu-huong.md"],
        "truong": [_t("chu_de", "Chủ đề muốn theo dõi (không bắt buộc)", "chu", goi_y="Để trống: em suy từ ngành trong Bộ não")],
        "giao": "Làm BẢN TIN NGÀNH hôm nay theo file 12 (WebSearch). 1.4.2: ưu tiên NGUỒN GỐC (trang báo / hãng / cơ quan đăng tin), không lấy trang "
                "tổng hợp lại; mỗi tin ghi NGÀY ĐĂNG GỐC đúng như nguồn, tin cũ hơn 48 giờ thì nói rõ «tin cũ N ngày», không dán nhãn «mới».",
    },
    "video_tho": {
        "nhom": "quay_dung", "ten": "Video thô → hướng edit", "mo_ta": "Xem clip đã quay, gợi ý dạng video và câu lệnh Studio.",
        "meo": "Chọn một hay nhiều clip vừa quay. Em xem khung hình, nhịp, độ dài rồi nói clip này làm được những dạng video nào, "
               "kèm định hướng edit và câu lệnh Studio — bấm «Dựng ngay theo câu lệnh này» là Studio mở việc dựng với đúng clip. "
               "Em nghe được lời nói trong clip (Whisper của Studio), ô ghi chú chỉ cần khi muốn dặn thêm.",
        "doc": ["04-video-tho-tim-mau-edit.md"],
        "truong": [_t("video", "Clip quay thô", "tep", chon="video", nhieu=True, bat_buoc=True),
                   _t("ghi_chu", "Trong clip nói ý gì, muốn video kiểu gì (không bắt buộc)")],
        "giao": "Làm theo file 04: xem video thô (chạy doc_video.py cho từng clip — 1.4.2: kết quả có `loi_noi` = LỜI NÓI trong clip và tệp loi.txt "
                "theo giây; mở 2 ảnh để xem), nói làm được những dạng video nào, đưa định hướng edit và CÂU LỆNH STUDIO viết sẵn trong MỘT khối code "
                "(giao diện có nút «Dựng ngay theo câu lệnh này» mở việc dựng kèm đúng clip).",
    },
    "huong_dan_quay": {
        "nhom": "quay_dung", "ten": "Video mẫu → hướng dẫn quay", "mo_ta": "Thẻ hướng dẫn quay từng cảnh cho sản phẩm của kênh.",
        "meo": "Gửi video mẫu (tệp, link hoặc vài ảnh chụp màn hình) để em tách cấu trúc, góc máy, nhịp rồi chuyển sang sản phẩm của anh chị. "
               "Chưa có video mẫu vẫn bấm được: em tự đề xuất dạng video hợp mục tiêu kênh. Chỉ học cách làm, không chép nội dung.",
        "doc": ["05-video-mau-huong-dan-quay.md", "07-kich-ban-y-tuong.md"],
        "truong": [_t("link", "Link video mẫu", "link"),
                   _t("video", "Hoặc tệp video mẫu", "tep", chon="video"),
                   _t("anh", "Hoặc ảnh chụp các cảnh chính", "tep", chon="anh", nhieu=True),
                   _t("san_pham", "Quay cho sản phẩm, dịch vụ nào (không bắt buộc)", "chu")],
        "giao": "Viết THẺ HƯỚNG DẪN QUAY theo file 05 (có video mẫu → mục 1; không có → mục 2, tự đề xuất, đọc thêm file 07 khi cần).",
    },
    "cham_diem": {
        "nhom": "truoc_dang", "ten": "Chấm điểm trước khi đăng", "mo_ta": "Chấm 100 điểm, kiểm vi phạm, chỉ chỗ sửa theo mốc giây.",
        "meo": "Gửi video đã dựng (hoặc chỉ kịch bản chữ, caption). Em chấm 10 tiêu chí, soát từ ngữ dễ bị gỡ bài và kết luận: "
               "đăng được, sửa rồi đăng, hay không nên đăng. Ghi ý chính nói trong video để em chấm phần lời.",
        "doc": ["08-cham-diem-vi-pham.md", "04-video-tho-tim-mau-edit.md"],
        "truong": [_t("video", "Video đã dựng", "tep", chon="video"),
                   _t("link", "Hoặc link video", "link"),
                   _t("caption", "Caption, kịch bản chữ hoặc ý chính nói trong video", goi_y="Chỉ có chữ, chưa có video cũng chấm được")],
        "it_nhat": ["video", "link", "caption"],
        "giao": "CHẤM ĐIỂM TRƯỚC KHI ĐĂNG theo file 08 (xem video bằng doc_video.py như file 04 mục 1; chỉ có chữ thì chấm trên kịch bản chữ).",
    },
    "caption": {
        "nhom": "truoc_dang", "ten": "Caption, tiêu đề, hashtag", "mo_ta": "Viết riêng cho từng nền tảng, đã soát vi phạm.",
        "meo": "Ghi video nói về gì. Em viết caption, tiêu đề, hashtag và chữ ảnh bìa cho từng nền tảng được chọn. "
               "Không chọn nền tảng thì em làm theo nền tảng chính trong Bộ não.",
        "doc": ["09-caption-hashtag.md", "08-cham-diem-vi-pham.md"],
        "truong": [_t("noi_dung", "Video nói về gì", bat_buoc=True, goi_y="Dán kịch bản hoặc tóm tắt 2–3 câu"),
                   _t("nen_tang", "Nền tảng", "chon", lua_chon=NEN_TANG)],
        "giao": "Viết CAPTION, TIÊU ĐỀ, HASHTAG, gợi ý ẢNH BÌA theo file 09 (tự soát vi phạm theo file 08).",
    },
    "so_lieu": {
        "nhom": "sau_dang", "ten": "Đọc số liệu tuần", "mo_ta": "Từ ảnh chụp mục Phân tích ra 3 quyết định cho tuần tới.",
        "meo": "Dán link kênh để em tự đọc số liệu (YouTube đọc đủ; TikTok đọc được số tổng, số từng video cần ảnh chụp), "
               "hoặc chụp mục Phân tích 7 ngày, hoặc gõ số. Em so với tuần trước trong Nhật ký, đưa 3 quyết định và ghi vào Bộ não.",
        "doc": ["10-so-lieu-tuan.md"],
        "truong": [_t("link", "Link kênh (em tự đọc số liệu)", "link"),
                   _t("anh", "Ảnh chụp mục Phân tích", "tep", chon="anh", nhieu=True),
                   _t("so", "Hoặc gõ số liệu", goi_y="Ví dụ: 5 video, tổng 42.000 lượt xem, +180 theo dõi, video tốt nhất 21.000")],
        "it_nhat": ["link", "anh", "so"],
        "giao": "ĐỌC SỐ LIỆU TUẦN theo file 10. Có link kênh → CHẠY TRƯỚC `doc_kenh.py` (lệnh ở lời dặn) để có số thật, rồi mới dùng ảnh / số gõ "
                "cho phần thiếu. Thẻ số liệu, 3 quyết định cho tuần tới, rồi ghi một dòng vào mục 10 (Nhật ký kênh) của Bộ não.",
    },
    "kham_kenh": {
        "nhom": "sau_dang", "ten": "Khám kênh", "mo_ta": "Chấm 8 tiêu chí, 3 việc phải sửa ngay, kế hoạch 7 ngày.",
        "meo": "Dán link kênh — em tự đọc số liệu (YouTube: từng video; TikTok: số tổng theo dõi / lượt thích, TikTok chặn đọc từng video tự động). "
               "Kèm ảnh chụp lưới video / mục Phân tích thì em chấm đủ hơn. Số nào không đọc rõ em ghi «không rõ», không đoán.",
        "doc": ["03-kham-kenh.md"],
        "truong": [_t("link", "Link kênh", "link"),
                   _t("anh", "Ảnh chụp trang kênh, lưới video", "tep", chon="anh", nhieu=True)],
        "it_nhat": ["link", "anh"],
        "giao": "KHÁM KÊNH theo file 03. Bước đầu: CHẠY `doc_kenh.py` với link (lệnh ở lời dặn) → đọc so-lieu.csv / kenh.json (số thật). "
                "Script báo không đọc được phần nào thì chấm phần đó trên ảnh đã gửi, thiếu thì nhờ gửi ảnh đúng như file dặn. Không dùng WebFetch cho TikTok/Facebook.",
    },
    "chien_luoc": {
        "nhom": "chien_luoc", "ten": "Chiến lược 90 ngày", "mo_ta": "Định vị, mảng nội dung, tần suất vừa sức, mốc chỉ số.",
        "meo": "Em dựng lộ trình theo đúng số giờ mỗi tuần và nguồn lực ghi trong Bộ não, mốc chỉ số tính từ điểm xuất phát thật. "
               "Nên nạp Bộ não trước, nếu chưa thì em làm bản tạm với chỗ trống để điền.",
        "doc": ["11-chien-luoc-kenh.md"],
        "truong": [_t("ghi_chu", "Điều muốn ưu tiên trong 90 ngày (không bắt buộc)")],
        "giao": "Lập CHIẾN LƯỢC XÂY KÊNH 90 NGÀY theo file 11: bản rút gọn trong chat, bản đầy đủ ghi thành tệp .md trong thư mục kết quả; "
                "sau đó ghi mảng nội dung và lịch mảng theo thứ vào mục 8 của Bộ não.",
    },
    "tu_dong": {
        "nhom": "chien_luoc", "ten": "Nhắc lịch đăng, lịch làm việc", "mo_ta": "Chốt nhịp làm việc; Studio tự chạy theo giờ ở «Lịch tự động».",
        "meo": "Studio TỰ CHẠY theo giờ ở nút «Lịch tự động» (góc Bộ não, bên phải): mặc định ý tưởng 7:00 mỗi sáng và đọc số liệu thứ 2 8:00, "
               "đổi giờ / thêm lịch ở đó. Ở đây em chốt với anh chị nhịp đăng bài và tạo thêm lịch nhắc cho điện thoại (.ics) nếu muốn.",
        "doc": ["02-cai-dat-tu-dong.md"],
        "truong": [_t("ghi_chu", "Muốn được nhắc việc gì, vào lúc nào (không bắt buộc)", goi_y="Ví dụ: đăng 19h thứ 3-5-7, đọc số liệu sáng thứ 2")],
        "giao": "Làm phần CÀI ĐẶT theo file 02 trong điều kiện của Studio 1.4.2: Studio CÓ lịch tự động (nút «Lịch tự động» ở góc Bộ não — khách "
                "đổi giờ, bật/tắt, thêm lịch ở đó; mặc định ý tưởng 7:00 hằng ngày, đọc số liệu thứ 2 8:00). Chốt nhịp đăng với khách, nói khách chỉnh "
                "lịch ở nút đó cho khớp; muốn nhắc trên điện thoại thì thêm .ics (tao_lich_nhac.py). Ghi lựa chọn vào mục 9 của Bộ não.",
    },
    # hai việc của dòng trạng thái Bộ não (không nằm trong lưới thẻ)
    "nap": {
        "nhom": "", "ten": "Nạp nhanh 5 phút", "mo_ta": "Bảy câu ngắn để em hiểu kênh và sản phẩm.",
        "meo": "Trả lời ngắn thôi, câu nào chưa biết cứ để trống. Em dựng Bộ não bản 1 ngay, chỗ thiếu ghi vào mục «Cần xác nhận» rồi hỏi dần khi làm việc.",
        "doc": ["01-nap-bo-nao.md"],
        "truong": [_t("a", "Kênh cá nhân hay doanh nghiệp? Bán gì, làm nghề gì, ở đâu?", bat_buoc=True),
                   _t("b", "1–3 sản phẩm bán chạy nhất: tên, giá, dùng để làm gì?", bat_buoc=True),
                   _t("c", "Vì sao khách chọn anh chị mà không chọn người khác?"),
                   _t("d", "Khách là ai, họ đang khổ vì điều gì?"),
                   _t("e", "Ai lên hình? Mỗi tuần dành được mấy giờ cho video? Quay bằng gì?"),
                   _t("f", "Kênh đang mang lại bao nhiêu đơn hoặc khách mỗi tháng, 3 tháng tới muốn đạt gì?"),
                   _t("g", "Link kênh đang có, và điều tuyệt đối không muốn nói trên video?"),
                   _t("tai_lieu", "Tài liệu có sẵn: bảng giá, catalog, giới thiệu (không bắt buộc)", "tep", chon="tai_lieu", nhieu=True)],
        "giao": "NẠP BỘ NÃO theo file 01 (Cách 1, người dùng đã trả lời 7 câu a–g ngay dưới đây — KHÔNG gửi lại bảng câu hỏi): dựng Bộ não bản 1 "
                "theo mục 5 của file 01 và khung `dao-dien/assets/mau-bo-nao.md`, GHI vào tệp Bộ não, rồi gửi tin «Em hiểu anh/chị như sau» "
                "(tóm tắt 5 dòng + tối đa 3 câu hỏi a, b, c còn thiếu; ngành có quy định riêng thì câu giấy tờ là bắt buộc).",
    },
    "cap_nhat": {
        "nhom": "", "ten": "Cập nhật Bộ não", "mo_ta": "Sản phẩm mới, giá mới, đổi mục tiêu, bài học vừa rút ra.",
        "meo": "Ghi điều thay đổi bằng lời thường. Em sửa đúng mục trong Bộ não, tăng số phiên bản và báo lại đã đổi gì.",
        "doc": ["01-nap-bo-nao.md"],
        "truong": [_t("thay_doi", "Có gì mới cần ghi vào Bộ não", bat_buoc=True, goi_y="Ví dụ: thêm sản phẩm ghế xếp giá 890.000đ; từ nay không nhắc tên đối thủ"),
                   _t("tai_lieu", "Tài liệu kèm theo (không bắt buộc)", "tep", chon="tai_lieu", nhieu=True)],
        "giao": "CẬP NHẬT BỘ NÃO: đọc tệp Bộ não hiện có, sửa đúng các mục liên quan theo thay đổi dưới đây (giữ nguyên phần khác), tăng số Phiên bản, "
                "sửa ngày Cập nhật và Độ đầy, rồi báo ngắn đã đổi gì. Chưa có Bộ não thì dựng bản 1 từ thông tin này theo file 01.",
    },
}

LOI_DAN = """[STUDIO · ĐẠO DIỄN KÊNH] Trong việc này bạn là AGENT ĐẠO DIỄN GENOS của kênh “{kenh}” (hồ sơ `{ho_so}`), chạy ngầm sau Studio trên máy người dùng.
Đây KHÔNG phải việc dựng video: không mở phiếu, không chạy quy trình Đọc / Tư duy / Dựng, không gọi các lệnh dựng của Studio, không giao video.

ĐỌC TRƯỚC KHI LÀM
- Phần cốt lõi của `{goi}/SKILL.md` (cách nói, bản đồ việc, nguyên tắc nghề, giới hạn) máy đã chép ngay dưới đây — KHÔNG cần Read lại SKILL.md.
  Chỉ đọc ĐÚNG file hướng dẫn của việc được giao (nêu trong yêu cầu), nằm ở `{goi}/references/`. Việc phát sinh ở tin sau: tra «Bản đồ việc»
  dưới đây rồi đọc file tương ứng. Đừng đọc hết một lúc.
{loi_skill}

BỘ NÃO CỦA KÊNH (Bước 0 của skill)
- Tệp: `{bo_nao}` — {trang_bo_nao}
- Đây là nơi DUY NHẤT của Bộ não. Không tìm trong «Kiến thức dự án», không hỏi người dùng gửi file Bộ não.
- Cần lưu (sản phẩm mới, lịch mảng, cài đặt, nhật ký, video vừa viết): GHI THẲNG vào tệp đó bằng Write / Edit theo khung
  `{goi}/assets/mau-bo-nao.md`, tăng số Phiên bản, sửa ngày Cập nhật, rồi báo một dòng «Em đã ghi vào Bộ não: …».
  Bỏ phần skill dặn «xuất file mới rồi thay trong Dự án».
- Chưa có Bộ não mà được giao việc cụ thể: làm luôn với thông tin đang có, chỗ thiếu để `[điền …]`, và một lựa chọn cuối tin là
  «Nạp nhanh 5 phút» (người dùng bấm nút cùng tên ở góc «Bộ não của kênh», bên phải khu Đạo diễn trong Studio).

KHÁC VỚI SKILL GỐC (skill viết cho Claude chat, ở đây là Studio trên máy tính)
- Không có `/mnt/…`, không có công cụ trình bày file. Kết quả (kịch bản, thẻ hướng dẫn, kế hoạch, caption) trả THẲNG trong câu trả lời.
- `<skill>` = `{goi}` (tính từ thư mục đang chạy). Python: `"{py}"`. Thư mục kết quả của việc này: `{ra}`.
  · Đọc video:  `"{py}" {goi}/scripts/doc_video.py "<video>" --out "{ra}"`  rồi Read 2 ảnh nó in ra.
  · Vẽ ảnh thẻ: `"{py}" {goi}/scripts/ve_the.py "<the.json>" --out "{ra}"`  (tệp JSON mô tả thẻ cũng ghi vào thư mục kết quả).
    Vẽ xong, viết RIÊNG MỘT DÒNG: `{dau_anh} <đường dẫn đầy đủ tới tệp PNG>` — Studio hiện ảnh ngay tại dòng đó.
  · Lịch nhắc:  `"{py}" {goi}/scripts/tao_lich_nhac.py --viec "…" --out "{ra}/lich-nhac.ics"`.
  · Đọc kênh (1.4.2): `"{py}" {goi}/scripts/doc_kenh.py "<link kênh TikTok / YouTube>" --out "{ra}" [--so 30]` → so-lieu.csv + kenh.json
    (YouTube đủ từng video; TikTok: số tổng, từng video cần ảnh chụp — TikTok bắt captcha, Studio không vượt). Dùng TRƯỚC WebFetch.
  · Tìm video mẫu (1.4.2): `"{py}" {goi}/scripts/tim_mau.py "<từ khoá>" --out "{ra}" [--so 15] [--shorts]` → video thật trên YouTube + lượt xem.
  · Tệp dài (bản đầy đủ chiến lược, lịch nội dung…): ghi vào thư mục kết quả và nêu đường dẫn trong câu trả lời.
  Script lỗi thì làm theo cách thay thế của skill (thẻ chữ, nhờ ảnh chụp). Không nói chuyện kỹ thuật với người dùng.
- KHÔNG ghi, sửa bất cứ thứ gì trong `{goi}/` hay mã của Studio. Chỉ ghi tệp Bộ não và thư mục kết quả.
- Có WebSearch / WebFetch để tìm kênh, tin ngành, đọc trang kênh. TikTok, Facebook hay chặn: đọc thử, không được thì nhờ ảnh chụp như skill dặn.
- Người dùng ĐANG dùng Studio GenOS: không giới thiệu Studio, không mời CapCut. Khi cần edit, đưa định hướng edit và CÂU LỆNH STUDIO
  viết sẵn trong khối code để họ dán vào một việc dựng mới của hồ sơ này (nút «Việc mới»).
- Phiếu Word, bản điện thoại, hướng dẫn tạo Dự án Claude: không dùng ở đây. Nạp Bộ não là qua nút «Nạp nhanh 5 phút» hoặc trả lời trong chat.
- Xưng “em”, gọi người dùng “anh” hoặc “chị” theo cách họ tự xưng; chưa rõ thì “anh/chị”. Tiếng Việt đủ dấu, gọn, không sáo rỗng.
  Vẫn giữ độ dài như skill dặn (tin thường khoảng 15 dòng, tin giao sản phẩm khoảng 30 dòng). Bảng tối đa 3 cột.
- Dòng `[STUDIO] … [sk-…]` nếu xuất hiện trong tin người dùng là mã sổ của Studio: bỏ qua.
- 1.4.2: câu cần hỏi người dùng (giấy tờ, giá, chi tiết sản phẩm…) → trước khi hỏi, xem mục «Cần xác nhận» của Bộ não: câu đó đã được hỏi ở tab
  khác mà chưa có trả lời thì KHÔNG hỏi lại — làm tiếp với `[điền …]` và nhắc một dòng «còn chờ anh chị trả lời: …». Câu mới thì ghi vào mục đó.

BƯỚC TIẾP THEO — thay cho «danh sách lựa chọn đánh số ở cuối tin» của skill
- Kết thúc MỌI câu trả lời bằng đúng khối sau (Studio hiện mỗi dòng thành một nút bấm; bấm = gửi nguyên văn dòng đó cho bạn):
  {dau_tiep}
  - <lựa chọn 1>
  - <lựa chọn 2>
- 1 đến 4 lựa chọn, mỗi dòng dưới 70 ký tự, là một câu TỰ ĐỦ NGHĨA để làm tiếp (ví dụ «Viết thêm một phương án khác cho kịch bản này»),
  không đánh số, không viết «1», «2». Sau khối này không viết gì thêm.
- Câu hỏi cần người dùng gõ trả lời (a, b, c) đặt trong thân tin, TRƯỚC khối {dau_tiep}.

HÔM NAY: {hom_nay} (giờ Việt Nam).
THÔNG TIN HỒ SƠ KÊNH TRONG STUDIO (tham khảo, Bộ não vẫn là chính): tên kênh “{kenh}”{them_ho_so}.
"""

THU = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"]


def p_bo_nao(ho_so):
    return os.path.join(D.CN, ho_so, TEN_BO_NAO)


def thu_ra(vid):
    return os.path.join(D.DATA, "dao-dien", vid)


def la_viec(v):
    return isinstance(v, dict) and v.get("loai") == LOAI


def _xuoi(p):
    return str(p).replace("\\", "/")


def _hom_nay():
    t = time.gmtime(time.time() + 7 * 3600)                     # giờ Việt Nam (UTC+7), không phụ thuộc múi giờ máy
    return f"{THU[t.tm_wday]}, ngày {t.tm_mday:02d}/{t.tm_mon:02d}/{t.tm_year}, {t.tm_hour:02d}:{t.tm_min:02d}"


def bo_nao(ho_so, kem_noi_dung=True):
    """trạng thái Bộ não Đạo diễn của hồ sơ → {co, phien_ban, cap_nhat, do_day, tom_tat[], can_xac_nhan, sua_luc, noi_dung}"""
    p = p_bo_nao(ho_so)
    chu = D.doc_chu(p) if os.path.isfile(p) else ""
    kq = {"co": bool(chu.strip()), "tep": _xuoi(os.path.relpath(p, D.SKILL)), "phien_ban": "", "cap_nhat": "", "do_day": "", "ten": "",
          "tom_tat": [], "can_xac_nhan": 0, "sua_luc": 0}
    if not kq["co"]:
        return kq
    try:
        kq["sua_luc"] = os.path.getmtime(p)
    except OSError:
        pass
    m = re.search(r"^#\s*BỘ NÃO\s*[:：]\s*(.+)$", chu, re.M | re.I)
    kq["ten"] = m.group(1).strip() if m else ""
    for khoa, mau in (("phien_ban", r"Phiên bản\s*[:：]\s*([^·|\n]+)"), ("cap_nhat", r"Cập nhật\s*[:：]\s*([^·|\n]+)"),
                      ("do_day", r"Độ đầy\s*[:：]\s*([^·|\n]+)")):
        m = re.search(mau, chu, re.I)
        kq[khoa] = m.group(1).strip()[:40] if m else ""
    m = re.search(r"^##\s*0\..*?\n(.*?)(?=^##\s)", chu, re.M | re.S)
    if m:
        kq["tom_tat"] = [re.sub(r"^\s*[-*•]\s*", "", d).strip()[:220] for d in m.group(1).splitlines() if d.strip()][:6]
    m = re.search(r"^##\s*Cần xác nhận.*?\n(.*)\Z", chu, re.M | re.S)
    if m:
        kq["can_xac_nhan"] = len([d for d in m.group(1).splitlines() if re.match(r"\s*[-*•]\s*\S", d) and "<" not in d[:6]])
    if kem_noi_dung:
        kq["noi_dung"] = chu[:200000]                           # bằng trần của luu_bo_nao: sửa / xuất không được cắt mất phần đuôi
    return kq


def bang(ho_so):
    """GET /api/ho-so/<hs>/dao-dien → mọi thứ giao diện cần để vẽ khối «Đạo diễn kênh»"""
    D.chi_tiet_ho_so(ho_so)                                     # hồ sơ không có → KeyError → 404
    viec = [dict({k: v[k] for k in ("nhom", "ten", "mo_ta", "meo", "truong")}, ma=ma, it_nhat=v.get("it_nhat") or [])
            for ma, v in VIEC.items()]
    gan_day = []
    try:
        for v in D.ds_viec(ho_so):
            if v.get("loai") == LOAI:
                gan_day.append({"id": v["id"], "ten": v.get("ten"), "cap_nhat": v.get("cap_nhat") or v.get("tao_luc")})
    except Exception:
        gan_day = []
    tab_viec, cu = {}, []
    for g in gan_day:                                           # việc nào là đoạn chat của tab nào; việc không thuộc tab = việc kiểu cũ
        try:
            t = D.doc_viec(g["id"]).get("dd_tab")
        except Exception:
            t = None
        if t and t not in tab_viec:
            tab_viec[t] = g["id"]
        elif not t:
            try:                                                # 1.4.2 (V1-2): việc cũ RỖNG (bấm tab rồi bỏ) không liệt kê
                if not (D.doc_viec(g["id"]).get("tin") or []):
                    continue
            except Exception:
                pass
            cu.append(g)
    mau = ""
    try:
        mau = D.doc_chu(os.path.join(D.SKILL, GOI, "assets", "mau-bo-nao.md"))
    except Exception:
        pass
    tu_ho_so = {}
    try:                                                        # 1.4.2 (4.7): điều khách đã khai lúc tạo kênh → điền sẵn Nạp nhanh, không hỏi lại
        ch = D.chi_tiet_ho_so(ho_so) or {}
        gt = ((ch.get("cau_hinh") or {}).get("gu_tao") or {}) if isinstance(ch.get("cau_hinh"), dict) else {}
        ten_k = ((ch.get("cau_hinh") or {}).get("kenh") or {}).get("ten") if isinstance(ch.get("cau_hinh"), dict) else ""
        if gt.get("ve") or ten_k:
            tu_ho_so["a"] = (f"Kênh «{ten_k}»" if ten_k else "") + (f" — nói về: {gt['ve']}" if gt.get("ve") else "")
        if gt.get("link") or gt.get("cam"):
            tu_ho_so["g"] = "; ".join(x for x in (gt.get("link") and f"Link: {gt['link']}", gt.get("cam") and f"Không muốn: {gt['cam']}") if x)
    except Exception:
        tu_ho_so = {}
    return {"nhom": NHOM, "viec": viec, "bo_nao": bo_nao(ho_so), "tu_ho_so": tu_ho_so, "gan_day": gan_day[:6], "dau_tiep": DAU_TIEP, "dau_anh": DAU_ANH,
            "tab": [{k: t[k] for k in ("ma", "ten", "mo_ta", "viec")} for t in TAB], "tab_viec": tab_viec, "viec_cu": cu[:12], "mau": mau}


def p_phieu():
    return os.path.join(D.SKILL, GOI, "assets", "Phieu-nap-bo-nao-Agent-Dao-Dien-GenOS.docx")


def _dd_dang_chay(sv, ho_so):
    """1.4.0 (rà soát, nhỏ 8): một việc Đạo diễn của hồ sơ này đang có lượt AI / đang chờ chạy (AI có thể đang tự ghi Bộ não)"""
    dc = getattr(sv, "DONG_CO", None) if sv is not None else None
    if dc is None:
        return False
    with dc.khoa:
        ids = set(dc.chay) | {v for v, ds in dc.cho_viec.items() if ds} | {j.get("viec") for j in dc.cho_nang}
    for vid in ids:
        try:
            v = D.doc_viec(vid)
        except Exception:
            continue
        if la_viec(v) and v.get("ho_so") == ho_so:
            return True
    return False


def luu_bo_nao(ho_so, chu, sv=None):
    """người dùng tự nhập / nhập từ tệp → ghi thẳng tệp Bộ não của hồ sơ (ghi nguyên tử, có bản .bak của lần trước).
    1.4.0: Đạo diễn của hồ sơ đang trả lời (có thể đang tự ghi Bộ não) → từ chối, không để hai bên đè nhau."""
    D.chi_tiet_ho_so(ho_so)
    if _dd_dang_chay(sv, ho_so):
        raise ValueError("Đạo diễn đang trả lời và có thể đang ghi Bộ não — đợi trả lời xong rồi lưu lại (nội dung vẫn còn trong ô)")
    chu = str(chu or "").replace("\r\n", "\n").strip()
    if len(chu) < 20:
        raise ValueError("Bộ não còn trống — điền ít nhất vài dòng về kênh rồi lưu")
    if len(chu) > 200000:
        raise ValueError("Bộ não quá dài (tối đa 200.000 ký tự)")
    p = p_bo_nao(ho_so)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    D.ghi_chu(p, chu + "\n")
    return {"ok": True, "bo_nao": bo_nao(ho_so)}


_KHOA_TAB = threading.Lock()                      # tìm + tạo việc của tab phải nguyên tử (máy chủ đa luồng, hai tab trình duyệt)


def viec_tab(ho_so, tab, moi=False):
    """đoạn chat liên tục của (hồ sơ, tab): có rồi thì trả về, chưa có (hoặc moi=True «Bắt đầu lại») thì tạo việc rỗng loại dao_dien"""
    with _KHOA_TAB:
        return _viec_tab(ho_so, tab, moi)


def _viec_tab(ho_so, tab, moi=False):
    t = next((x for x in TAB if x["ma"] == tab), None)
    if not t:
        raise ValueError("không có hướng làm việc này")
    D.chi_tiet_ho_so(ho_so)
    cu = None
    for s in D.ds_viec(ho_so):
        if s.get("loai") != LOAI:
            continue
        try:
            v = D.doc_viec(s["id"])
        except Exception:
            continue
        if v.get("dd_tab") == tab and (cu is None or (v.get("cap_nhat") or 0) > (cu.get("cap_nhat") or 0)):
            cu = v
    if cu and (not moi or not (cu.get("tin") or [])):          # 1.4.2 (V1-2): đoạn chat của tab còn rỗng → dùng lại, không đẻ thêm việc rỗng
        return cu
    if cu:                                                      # bắt đầu lại: đoạn chat cũ thành «việc cũ», không xoá
        D.sua_viec(cu["id"], lambda x: (x.__setitem__("dd_tab_cu", tab), x.pop("dd_tab", None)))
    v = D.tao_viec(ho_so, "Đạo diễn · " + t["ten"], loai=LOAI)
    ra = thu_ra(v["id"])
    os.makedirs(ra, exist_ok=True)
    D.sua_viec(v["id"], lambda x: (x.__setitem__("dd_tab", tab),
                                   x.__setitem__("thu_muc_doc", sorted(set(x.get("thu_muc_doc") or []) | {ra})[-30:])))
    return D.doc_viec(v["id"])


def loi_dau(v):
    """lời dặn đầu phiên của việc Đạo diễn (động cơ ghép trước tin đầu của MỌI phiên Claude mới của việc này)"""
    hs = v["ho_so"]
    c = D.doc_json(os.path.join(D.CN, hs, "cau-hinh.json"), {})
    kenh = (c.get("kenh") or {}).get("ten") or hs
    bn = bo_nao(hs, kem_noi_dung=False)
    them = []
    if (c.get("kenh") or {}).get("seri"):
        them.append(f"seri “{c['kenh']['seri']}”")
    if c.get("tu_giu"):
        them.append("từ riêng phải giữ nguyên: " + ", ".join(str(x) for x in c["tu_giu"][:20]))
    if os.path.isfile(os.path.join(D.CN, hs, "BAN-SAC.md")):
        them.append(f"điều kênh đã dặn khi dựng video nằm ở `nao/ca-nhan/{hs}/BAN-SAC.md` (đọc khi cần giọng, điều cấm của kênh)")
    trang = (f"ĐÃ CÓ (phiên bản {bn['phien_ban'] or '?'}, cập nhật {bn['cap_nhat'] or '?'}). Đọc hết trước khi làm." if bn["co"]
             else "CHƯA CÓ (người dùng mới). Khi nạp, tạo tệp này.")
    loi = LOI_DAN.format(loi_skill=loi_skill_cot_loi(), kenh=kenh, ho_so=hs, goi=GOI, bo_nao=bn["tep"], trang_bo_nao=trang, py=_xuoi(D.py_skill()),
                         ra=_xuoi(thu_ra(v["id"])), dau_anh=DAU_ANH, dau_tiep=DAU_TIEP, hom_nay=_hom_nay(),
                         them_ho_so=("; " + "; ".join(them)) if them else "")
    tab = next((x for x in TAB if x["ma"] == v.get("dd_tab")), None)
    if tab:
        loi += (f"\nHƯỚNG LÀM VIỆC CỦA ĐOẠN CHAT NÀY: «{tab['ten']}» — {tab['dan']}\n"
                "Người dùng đã chọn tab này trong khu Đạo diễn kênh rồi nhắn tự do hoặc thả tệp vào: hiểu MỌI tin theo hướng này, không hỏi lại "
                "«anh/chị muốn làm việc gì». Tự chọn việc khớp nhất trong các việc dưới đây và đọc đúng file hướng dẫn của nó TRƯỚC khi làm:\n"
                + "\n".join(f"- {VIEC[m]['ten']}: " + ", ".join(f"`{GOI}/references/{f}`" for f in VIEC[m]["doc"]) for m in tab["viec"])
                + "\nTin nằm ngoài hướng này vẫn làm, tra «Bản đồ việc» trong SKILL.md. Đây là đoạn chat liên tục của kênh cho hướng này: "
                  "nhớ những gì đã làm ở các tin trước.\n")
    return loi


def _loc_tep(ds, duoi, toi_da=12):
    ra = []
    for x in ds or []:
        x = os.path.normpath(str(x))
        if x.lower().endswith(duoi) and os.path.isfile(x) and x not in ra:
            ra.append(x)
    return ra[:toi_da]


def _khoi_tep(video, anh, tl_them, khac=()):
    """danh sách tệp người dùng gửi (đường dẫn thật trên máy) cho AI"""
    dong = [f"- video: {p}" for p in video] + [f"- ảnh: {p}" for p in anh]
    for x in tl_them or []:                                     # (gốc, bản chữ[, lỗi]) từ server.chuan_bi_them
        goc, ban = x[0], x[1]
        dong.append(f"- tài liệu: {goc}" + (f" (bản chữ để đọc: {ban})" if ban and ban != goc else "")
                    + (f" (chưa chuyển được sang chữ: {x[2]})" if len(x) > 2 else ""))
    dong += [f"- tệp: {p}" for p in khac]
    return ("\n\nTỆP NGƯỜI DÙNG GỬI KÈM (đã nằm trên máy, đọc được bằng Read; video thì đọc bằng doc_video.py):\n" + "\n".join(dong)) if dong else ""


def sang_dung(sv, vid, b):
    """1.4.2 (4.4): POST /api/viec/<việc Đạo diễn>/sang-dung {noi_dung, tep?} → việc DỰNG mới cùng hồ sơ, gửi câu lệnh + clip đã đưa cho Đạo diễn
    (tin tep của việc Đạo diễn, hoặc `tep` khách chọn thêm). → {"id": việc mới}"""
    v = D.doc_viec(vid)
    if not la_viec(v):
        raise ValueError("chỉ dùng từ đoạn chat Đạo diễn")
    noi = str(b.get("noi_dung") or "").strip()[:8000]
    if len(noi) < 10:
        raise ValueError("câu lệnh trống")
    tep = [str(x) for x in (b.get("tep") or []) if os.path.isfile(str(x))] or [x for x in (v.get("dd_video") or []) if os.path.isfile(x)]
    moi = D.tao_viec(v["ho_so"])
    kq = sv.gui_tin(moi["id"], {"noi_dung": noi + ("" if tep else "\n\n(Chưa có clip — em chờ anh chị thả video quay thô vào đây.)"),
                                "tep": tep[:12]}, None) if tep else None
    if not tep:
        D.them_tin(moi["id"], "nguoi_dung", noi)
        D.them_tin(moi["id"], "he_thong", "Câu lệnh từ Đạo diễn đã sẵn ở đây. Thả video quay thô vào ô chat rồi gửi «Dựng theo câu lệnh trên» để bắt đầu.")
    return {"id": moi["id"], "da_gui": bool(kq), "so_clip": len(tep)}


def bat_dau(sv, ho_so, b):
    """POST /api/ho-so/<hs>/dao-dien {viec, truong: {ma: chữ | [chữ]}, tep: {ma: [đường dẫn]}} → việc mới loại dao_dien (đã gửi cho Claude).
    sv = mô-đun máy chủ (chuan_bi_them, _kiem_cong_gui, DONG_CO…). Lỗi đầu vào → ValueError."""
    D.chi_tiet_ho_so(ho_so)
    if "bo_nao" in b:                                           # nhập thủ công / nhập từ tệp
        return luu_bo_nao(ho_so, b.get("bo_nao"), sv)
    tab = str(b.get("tab") or "")
    ma = str(b.get("viec") or "")
    if tab and not ma:                                          # bấm tab: lấy (hoặc tạo) đoạn chat của hướng đó
        return viec_tab(ho_so, tab, moi=bool(b.get("moi")))
    vc = VIEC.get(ma)
    if not vc:
        raise ValueError("không có việc Đạo diễn này")
    truong, tep = b.get("truong") if isinstance(b.get("truong"), dict) else {}, b.get("tep") if isinstance(b.get("tep"), dict) else {}
    nhap, video, anh, tl, co = [], [], [], [], set()
    for t in vc["truong"]:
        k = t["ma"]
        if t["kieu"] == "tep":
            duoi = {"video": DUOI_VIDEO, "anh": DUOI_ANH, "tai_lieu": DUOI_TL + DUOI_ANH}[t["chon"]]
            ds = _loc_tep(tep.get(k), duoi, 12 if t.get("nhieu") else 1)
            if ds:
                co.add(k)
                for p in ds:
                    (video if p.lower().endswith(DUOI_VIDEO) else anh if p.lower().endswith(DUOI_ANH) else tl).append(p)
            continue
        gt = truong.get(k)
        if t["kieu"] == "chon":
            gt = ", ".join(str(x) for x in (gt if isinstance(gt, list) else []) if str(x) in t.get("lua_chon", []))
        gt = str(gt or "").strip()[:4000]
        if t["kieu"] == "link" and gt and not re.match(r"https?://\S+$", gt):
            raise ValueError(f"«{t['nhan']}» chưa phải đường link (bắt đầu bằng http:// hoặc https://)")
        if gt:
            co.add(k)
            nhap.append((k, re.sub(r"\s*\(không bắt buộc\)", "", t["nhan"]), gt))
    dong_ai = [f"- {k}. {nhan} → {gt}" if ma == "nap" else f"- {nhan}: {gt}" for k, nhan, gt in nhap]
    dong_nguoi = ([f"{k}. {gt}" for k, _, gt in nhap] if ma == "nap" else [nhap[0][2]] if len(nhap) == 1
                  else [f"{nhan}: {gt}" for _, nhan, gt in nhap])
    for t in vc["truong"]:
        if t.get("bat_buoc") and t["ma"] not in co:
            raise ValueError(f"còn thiếu: {t['nhan']}")
    if vc.get("it_nhat") and not co.intersection(vc["it_nhat"]):
        nhan = [t["nhan"].lower() for t in vc["truong"] if t["ma"] in vc["it_nhat"]]
        raise ValueError("cần ít nhất một trong các mục: " + "; ".join(nhan))
    sv._cong_truoc_gui()                                        # 1.4.0 (N7): bản bắt buộc cập nhật, máy đang tự sửa — như gui_tin
    sv._kiem_cong_gui()                                         # bản quyền + Claude sẵn sàng — kiểm TRƯỚC khi tạo việc
    moi = not tab                                               # có tab: gợi ý chạy NGAY TRONG đoạn chat của tab (tin gửi thêm)
    v = D.tao_viec(ho_so, "Đạo diễn · " + vc["ten"], loai=LOAI) if moi else viec_tab(ho_so, tab)
    vid = v["id"]
    try:
        ra = thu_ra(vid)
        os.makedirs(ra, exist_ok=True)
        them = sv.chuan_bi_them(vid, video, [], anh, [], tl, [], [])       # cấp quyền đọc thư mục chứa tệp + bản chữ của tài liệu
        if video:                                                # 1.4.2 (4.4): nhớ clip khách đưa — nút «Dựng ngay» kèm đúng clip này
            D.sua_viec(vid, lambda x: x.__setitem__("dd_video", sorted(set(x.get("dd_video") or []) | set(video))[-12:]))
        D.sua_viec(vid, lambda x: (x.__setitem__("dd_viec", ma),
                                   x.__setitem__("thu_muc_doc", sorted(set(x.get("thu_muc_doc") or []) | {ra})[-30:])))
        loi = (f"VIỆC ĐƯỢC GIAO — người dùng bấm «{vc['ten']}» trong khu Đạo diễn kênh.\n"
               f"Đọc trước: " + ", ".join(f"`{GOI}/references/{f}`" for f in vc["doc"]) + " (cốt lõi SKILL.md đã có trong lời dặn).\n"
               + vc["giao"]
               + ("\n\nNGƯỜI DÙNG NHẬP:\n" + "\n".join(dong_ai) if dong_ai else "\n\nNgười dùng không nhập gì thêm: tự quyết theo Bộ não.")
               + _khoi_tep(video, anh, them.get("tai_lieu")))
        D.them_tin(vid, "nguoi_dung", vc["ten"] + ("\n" + "\n".join(dong_nguoi) if dong_nguoi else ""),
                   tep=[os.path.basename(x) for x in video], anh=[os.path.basename(x) for x in anh],
                   tai_lieu=[os.path.basename(x) for x in tl])
        if moi:
            sv.DONG_CO.gui(vid, loi, nang=False)
        else:
            sv._gui_hoac_bao(vid, loi, nang=False)
    except Exception:
        if moi:
            try:
                D.xoa_viec(vid)                                 # không để việc rỗng khi chưa gửi được
            except Exception:
                pass
        raise
    return D.doc_viec(vid)


def _dat_ten_theo_cau_dau(vid, noi):
    """1.4.2 (V1-2): việc Đạo diễn còn tên chung («Đạo diễn · Lên chiến lược») → đổi theo câu đầu khách gửi (≤ 50 ký tự)"""
    try:
        v = D.doc_viec(vid)
        if any(t.get("vai") == "nguoi_dung" for t in v.get("tin") or []) or not noi.strip():
            return
        tab = next((t["ten"] for t in TAB if t["ma"] == v.get("dd_tab")), "")
        cau = re.sub(r"\s+", " ", noi.strip())[:50]
        D.sua_viec(vid, lambda x: x.__setitem__("ten", f"Đạo diễn · {tab + ' · ' if tab else ''}{cau}"))
    except Exception:
        pass


def gui_tiep(sv, vid, b, ma_tin=None):
    """tin người dùng gửi thêm trong việc Đạo diễn (ô soạn / nút lựa chọn): không sổ sự kiện dựng, không tách lô, không dọn ổ trước dựng"""
    noi = str(b.get("noi_dung") or "")[:12000].strip()

    def ds_(k, duoi, n=20):
        return _loc_tep(b.get(k), duoi, n)
    video = ds_("tep", DUOI_VIDEO) + ds_("mau", DUOI_VIDEO, 3)
    anh, tl = ds_("anh", DUOI_ANH, 40), ds_("tai_lieu", DUOI_TL, 12)
    khac = [os.path.normpath(str(x)) for x in (b.get("am") or []) if os.path.isfile(str(x))][:8]
    thu = [os.path.normpath(str(x)) for x in (b.get("thu_muc") or []) if os.path.isdir(str(x))][:5]
    if not noi and not (video or anh or tl or khac or thu):
        raise ValueError("chưa có nội dung")
    _dat_ten_theo_cau_dau(vid, noi)
    them = sv.chuan_bi_them(vid, video, [], anh, khac, tl, [], thu)
    loi = (noi or "(người dùng chỉ gửi tệp, không ghi gì)") + _khoi_tep(video, anh, them.get("tai_lieu"), khac)
    if thu:
        loi += "\n\nTHƯ MỤC NGƯỜI DÙNG KẾT NỐI (đọc được):\n" + "\n".join(f"- {d}" for d in thu)
    D.them_tin(vid, "nguoi_dung", noi, tep=[os.path.basename(x) for x in video], anh=[os.path.basename(x) for x in anh],
               am=[os.path.basename(x) for x in khac], tai_lieu=[os.path.basename(x) for x in tl],
               thu_muc=[os.path.basename(x.rstrip("\\/")) or x for x in thu], **({"ma_tin": ma_tin} if ma_tin else {}))
    sv._gui_hoac_bao(vid, loi, nang=False)
    return {"ok": True}
