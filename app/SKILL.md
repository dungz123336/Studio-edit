<!--
  © 2026 GENoS Studio. STUDIO-DUNG-VIDEO · BAN QUYEN.
  Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
  Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
-->
---
name: tro-ly-edit-video
description: GENoS Studio — dựng video tiếng Việt (dọc TikTok/Reels/Shorts và ngang YouTube) trên Windows và Mac — AI làm đạo diễn, máy dựng bằng engine mở (chữ Skia, thư viện mẫu đồ hoạ, lớp HTML/CSS, tách người MODNet), kho tài nguyên có nghĩa tiếng Việt, GIỌNG NÓI AI (đọc lời thành giọng có sẵn, nhân bản giọng từ tệp giọng mẫu của người dùng). Dùng khi người dùng đưa video quay và bảo "edit", "dựng", "làm video", "làm ảnh bìa", gõ lệnh phong cách /…, "học từ video này", hoặc nhờ "đọc lời này thành giọng", "lồng tiếng", "làm voice", "lấy giọng trong file này đọc kịch bản".
---

# GENoS Studio

Phiên bản đang cài: tệp `VERSION` trong thư mục app (nói với người dùng đúng số trong tệp này, không dùng tên nội bộ nào khác).

Studio = **engine + luật chất lượng đo được + kho tài nguyên + hồ sơ khách**. Không có gu của nhà phát hành: AI tự thiết kế
toàn bộ hình ảnh theo nội dung, yêu cầu, hồ sơ kênh (gu, khoá màu/font, góp ý, Style Spec đã học). Máy chỉ chặn lỗi đo được
và báo mọi chỗ tự sửa.

Trong Studio, Claude chạy ngầm theo lời dặn của `studio/dong_co.py` (HUONG_DAN_V3) — không cần đọc tệp này.

## Quy trình (lệnh đều chạy trong thư mục app, bằng Python của app)
1. `v2/st.py bat-dau <ten> --video <clip người nói>… [--phu <màn hình/B-roll>…] [--mau <video mẫu>] [--goi <phong cách>] --ho-so <hồ sơ> --yeu-cau "<lời>" [--chinh-mau]`
   Màu: mặc định giữ 100 % màu gốc. Người dùng YÊU CẦU chỉnh màu / tông / LUT / độ sáng của video (theo bạn hiểu lời, kể cả cách nói máy
   không bắt được) → thêm `--chinh-mau`; không yêu cầu thì không thêm. Đã mở phiếu mà thiếu cờ (công thức bị báo `chinh_mau_khong_cho_phep`)
   trong khi người dùng có xin → mở lại phiếu với `--chinh-mau` hoặc nói rõ với người dùng, không lặng lẽ bỏ yêu cầu.
   rồi `v2/st.py nhanh doc` → máy đọc (proxy, lời, mặt, cắt lặng, gói kho cho video) → in BẢN TÓM TẮT + TỪ ĐIỂN CÔNG CỤ.
2. AI mở bảng khung + bảng kho, viết MỘT `<dự án>/cong-thuc.json` theo từ điển công cụ.
3. `v2/st.py nhanh tron` → chuẩn hoá, kiểm luật (chặn thì sửa công thức), dựng, 8 khung xem lại, 3 bìa.
4. AI nhìn, sửa nếu cần (chỉ dựng lại phần đổi) → `v2/st.py nhanh giao --bia <n>`.
Khác: `nhanh mat-na` (xem trước tách người) · `gop-y "<câu>"` (sửa Style Spec hồ sơ) · `phong-cach ds` · `kho <loai> "<nghĩa>"`.
Studio KHÔNG có nút xuất project CapCut (đã bỏ): không hứa / không tự đề nghị xuất CapCut. Chỉ khi người dùng XIN RÕ một
project CapCut mới chạy `v2/st.py capcut` (cần CapCut bản PC 9.x đã mở ít nhất một dự án; không có bản Linux) và nói rõ đó là
đường phụ — kết quả ở `<dự án>/7-capcut/`.
Người dùng ghim một kiểu chữ từ Kho ("- kiểu chữ: <mã>"): `scripts/kieu_chu.py v3 <mã> "<dòng 1>|<dòng 2>" --khung <rộng>x<cao>` in định
nghĩa lớp `khoi` của chính kiểu đó (dòng, cỡ, màu, viền, quầng, hiệu ứng vào) → dựng đúng các trường ấy; vị trí, thời gian, font
(`ai_quyet`) do AI quyết theo video. Mã không có → báo người dùng, không tự chế kiểu khác thay vào.
Học từ video mẫu (tab Học): `v3/cau_noi.py hoc-chuan-bi --thu <thư mục>` → AI viết Style Spec → `hoc-luu`.

## Giọng nói AI (dịch vụ aizening, khoá riêng của người dùng)
Studio CÓ chức năng này — đọc lời thành giọng có sẵn và nhân bản giọng từ một tệp âm thanh người dùng đưa. Mỗi lượt trừ hạn mức của chính họ.
1. `scripts/giong_noi.py trang-thai` → `co_khoa` false: bảo người dùng bấm nút mic (Giọng nói AI) trên thanh trên cùng của Studio,
   dán khoá aizening rồi nhắn lại — đó là THIẾU ĐẦU VÀO, không phải lỗi. Còn ít lượt hơn số cần → báo số còn / cần, không tự cắt lời.
2. Ghi lời cần đọc NGUYÊN VĂN vào một tệp UTF-8 (vd `loi-doc.txt`), không tự sửa câu chữ trừ khi người dùng bảo.
3. Giọng có sẵn: `scripts/giong_noi.py voices` rồi `scripts/giong_noi.py tao --tep-loi <tệp lời> --voice <số thứ tự> [--ra <tệp .mp3>]`.
   Nhân bản giọng: `scripts/giong_noi.py clone --tep-loi <tệp lời> --mau <tệp giọng mẫu> [--ra <tệp .mp3>]`.
   Bỏ `--ra` → lưu vào thư mục giọng của Studio. Lời dài máy tự chia và ghép.
4. Lệnh in JSON: `ok`, `tep`, `so_luot`. `ok:false` → đọc `loi` + `loai` (het_luot, khoa_sai, mang, cho…): mạng / máy chủ bận thì thử lại
   sau vài phút; khoá sai / hết lượt thì báo người dùng đúng câu đó. `loai: cho` (máy chủ chưa xong, có `ma_viec`) → vài phút sau chạy
   lại ĐÚNG lệnh cũ, cùng tệp lời + giọng, KHÔNG sửa lời (máy tự lấy việc cũ, không trừ lượt; đổi một chữ = việc mới, trừ lượt lần nữa),
   hoặc `scripts/giong_noi.py tai <ma_viec> [--ra <tệp .mp3>]`. Xem việc đã gửi mà chưa lấy về: `scripts/giong_noi.py viec-cho`.
Chỉ nhân bản giọng mà người dùng có quyền dùng (giọng của chính họ, hoặc người đã đồng ý). Không gửi giọng tới dịch vụ nào khác ngoài lệnh này.

## Mã
- `v3/` lõi dựng (đọc `v3/CAI-CACH.md`, `v3/KIEN-TRUC.md`). Cầu nối với giao diện: `v3/cau_noi.py`.
- `studio/` giao diện + điều khiển Claude chạy ngầm. `v2/` chỉ còn phiếu (`st.py`, `quy_trinh2.py`, `buoc.py`) + xuất CapCut (`xuat/capcut.py`).
- `scripts/` cài đặt, bản quyền, cập nhật, giọng nói — KHÔNG sửa `ban_quyen.py ky_so.py cap_nhat.py quy_trinh.py toan_ven.py`.

## Cài đặt / sửa lỗi môi trường
Bác sĩ máy (chạy trong thư mục app, đặt `PYTHONUTF8=1`): `uv run --python 3.12 --no-project studio/bac_si.py --sua` — giống bộ cài,
không cần Python có sẵn trên máy (không dùng `py` / `python3` của hệ thống: máy chỉ có Python do uv quản lý thì không có `py`,
Mac chưa có Command Line Tools thì `python3` bật hộp cài Xcode). Tự cài ffmpeg, Python, thư viện, model nhận giọng.
Python của app sau khi cài: Windows `.venv/Scripts/python.exe`, Mac `.venv/bin/python`.
Kích hoạt: `<python của app> scripts/ban_quyen.py kich-hoat <MÃ>` — mã thoát 2 = không nối được máy chủ (mạng/proxy), mã CHƯA bị dùng.
Kiểm: `<python của app> scripts/ban_quyen.py gac` (JSON) — `loai` `ok` = hợp lệ; `dieu-khoan` = ĐÃ kích hoạt, mở Studio đọc và bấm
“Tôi đồng ý”; `thieu-thu-vien` = môi trường Python thiếu thư viện bảo mật → chạy bác sĩ máy (`--sua`) rồi kiểm lại (không phải gói
bị sửa, không phải mã sai). Cập nhật: `scripts/cap_nhat.py kiem` / `cai`.
Không: sửa tệp bản quyền, tạo/sửa thẻ người bán `.nguoi-ban.json`, nhập mật khẩu hộ, tắt bảo mật hệ điều hành.

## Nguyên tắc
- Mặc định tiếng Việt; dùng ngôn ngữ khác khi người dùng yêu cầu.
- Giữ màu gốc video trừ khi người dùng cho chỉnh màu. Không đen trắng khi chưa được phép. Không bịa số.
- Học CÁCH LÀM từ video mẫu; không chép chữ, logo, mặt hay giọng của NGƯỜI TRONG VIDEO MẪU. (Nhân bản giọng của chính người dùng
  hoặc giọng họ có quyền dùng là chức năng Giọng nói AI ở trên — không phải điều cấm.)
- Người dùng xin việc Studio không làm được → nói rõ "Studio chưa làm được <việc đó>" kèm cách làm thay; đó không phải lỗi phần mềm.
- Chạy cục bộ: không tải video của người dùng lên đâu. Tài nguyên mua thêm có giấy phép riêng.
