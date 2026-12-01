#!/usr/bin/env python3
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""PHIẾU QUY TRÌNH 12 BƯỚC của bản 1.x — ĐÃ THÔI DÙNG (1.2.23, C-24).

Bản 1.x mở phiếu bằng `quy_trinh.py bat-dau`, đánh dấu bước qua `nao.py nap/tim`, `ban_do_kho.py tim`, `tham_kho.py`, dung.py 1.x và
bắt `scripts/bia.py` khi giao — các công cụ đó đã gỡ khỏi gói. Lõi hiện tại dùng phiếu 2 của `v2/st.py` (v2/quy_trinh2.py giữ cổng bản
quyền + hồ sơ cho mỗi phiếu).

Tệp này chỉ còn `BUOC` — tên 12 bước để Studio (studio/du_lieu.ten_buoc) hiển thị PHIẾU CŨ đã lưu trên máy (.phieu-hien-tai.json,
.phieu-cu/, <dữ liệu Studio>/phieu/). Không còn ghi phiếu mới.
"""
import sys

BUOC = {1: "Nhận việc · phân loại · chọn hồ sơ", 2: "Nạp não (nao.py nap)", 3: "Đọc video: lời + hình + rung",
        4: "Cảm xúc + cấu trúc (nhật ký trong kịch bản)", 5: "Mượn kiến thức đúng vấn đề (nao.py tim)",
        6: "Biên kịch + cắt, đọc lại lời (--chi-cat)", 7: "Tra kho tài nguyên (ban_do_kho.py tim)",
        8: "Dựng (dung.py)", 9: "Chấm 3 lượt · bố cục · chữ", 10: "Trích khung ra NHÌN, sửa / giữ có lý do",
        11: "Giao: video + bìa theo hồ sơ + báo cáo", 12: "Góp ý → gop-y.md"}


if __name__ == "__main__":
    sys.exit("Phiếu 12 bước của bản 1.x đã thôi dùng (1.2.23). Dựng video: `v2/st.py bat-dau <ten> --video … --ho-so <hồ sơ> "
             "--yeu-cau \"…\"` rồi `v2/st.py nhanh doc` — xem SKILL.md.")
