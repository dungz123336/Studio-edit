# Đọc số liệu tuần và chỉnh hướng đi

Người dùng gửi ảnh chụp mục Phân tích hoặc Thông tin chi tiết (TikTok Studio, Meta Business Suite, YouTube Studio), file xuất số liệu, hoặc gõ số. Kết quả: **ảnh thẻ số liệu tuần**, **3 quyết định cho tuần tới**, và cập nhật Nhật ký trong Bộ não.

## 1. Gom số liệu

Nhờ người dùng gửi (nếu chưa có):

```
Bạn chụp giúp mình mục Phân tích 7 ngày (chụp bằng điện thoại là được):
1. Trang tổng quan: lượt xem, người theo dõi mới, lượt thích, bình luận, chia sẻ
2. Danh sách video trong tuần: lượt xem từng video
3. Nếu có: tỉ lệ xem hết, thời gian xem trung bình của 2-3 video
```

Đọc số trên ảnh. Số không rõ thì ghi "không rõ", đừng đoán.

## 2. Tính và so sánh

**Các chỉ số cần tính:**
- Tổng lượt xem.
- Lượt xem trung bình mỗi video.
- Người theo dõi mới.
- Tỉ lệ tương tác: (thích + bình luận + chia sẻ) / lượt xem.
- Tỉ lệ xem hết hoặc thời gian xem trung bình (nếu có).
- Số video đã đăng so với kế hoạch.

**So sánh:** với tuần trước trong mục Nhật ký của Bộ não. Chưa có tuần trước thì đây là mốc đầu tiên.

**Tìm khuôn mẫu:**
- **Top 2 video:** vì sao thắng (hook, chủ đề, dạng, giờ đăng).
- **Đáy 2 video:** vì sao thua.
- **Theo mảng nội dung:** mảng nào kéo xem, mảng nào ra tương tác hoặc ra đơn.

## 3. Ra quyết định cho tuần tới (đúng 3 quyết định)

1. **Nhân bản:** làm thêm gì giống video thắng (cùng hook, cùng dạng, đổi chủ đề).
2. **Bỏ hoặc sửa:** dừng hoặc sửa cái gì đang kéo kênh xuống.
3. **Thử mới:** một thử nghiệm nhỏ (dạng mới, giờ đăng mới, loạt nội dung mới).

Kèm **lịch 7 ngày tới**: mỗi ngày tên video, dạng, giờ đăng.

## 4. Ảnh thẻ

Chạy `scripts/ve_the.py` với `"loai": "so_lieu_tuan"`:
- `chi_so`: tối đa 4 ô (Lượt xem, Theo dõi mới, Tương tác, Xem TB/video). Ghi thay đổi so với tuần trước trong `ghi_chu`, ví dụ "+18%".
- `muc`:
  - "Video thắng" (kiểu `tot`).
  - "Cần bỏ hoặc sửa" (kiểu `can_sua`).
  - "3 quyết định tuần tới" (kiểu `ke_hoach`).
- Không cần `tieu_chi` và `diem_tong`.

Phần chữ kèm ảnh chỉ gồm 1 câu kết luận, lịch 7 ngày tới (mỗi ngày 1 dòng) và bước tiếp theo đánh số. Không lặp lại các số đã có trong ảnh.

## 5. Lưu bài học

Đề nghị cập nhật mục Nhật ký của Bộ não: ngày, các chỉ số chính, 3 quyết định. Cập nhật luôn mảng nội dung chính nếu tỉ lệ cần đổi. Xuất file Bộ não mới theo `references/01-nap-bo-nao.md` mục 7.
