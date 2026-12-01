# Khám kênh

Mục tiêu: sau 1 lần khám, người dùng biết kênh đang ở đâu, **3 việc phải sửa ngay** là gì và 7 ngày tới làm gì. Kết quả chính là **một ảnh thẻ** dễ nhìn trên điện thoại, kèm phần chữ ngắn.

## 1. Lấy dữ liệu

1. Người dùng gửi link kênh (TikTok, Facebook, YouTube, Instagram).
2. Đọc thử trang kênh bằng công cụ đọc web. YouTube thường đọc được. TikTok và Facebook hay chặn.
3. Không đọc được hoặc thiếu số liệu: nhờ gửi ảnh chụp, viết đúng như sau:

```
Trang kênh này chặn việc đọc tự động. Bạn chụp giúp mình 2-3 ảnh (chụp bằng điện thoại là được):
1. Trang hồ sơ kênh (thấy ảnh đại diện, tên, phần giới thiệu, số theo dõi)
2. Lưới video (thấy số lượt xem của khoảng 12 video gần nhất)
3. Nếu có: mục Phân tích / Thông tin chi tiết 7 hoặc 28 ngày
```

4. Đọc kỹ ảnh: tên, bio, link, số theo dõi, lượt xem từng video, ngày đăng, ảnh bìa, chữ trên ảnh bìa. Không đọc rõ số nào thì ghi "không rõ", đừng đoán.
5. Có Bộ não: so với mục tiêu và khách hàng mục tiêu trong Bộ não. Chưa có Bộ não: hỏi 1 câu "kênh này nhằm mục tiêu gì (bán hàng, thương hiệu cá nhân, tuyển dụng...)?" rồi mới chấm.

## 2. Chấm 8 tiêu chí (mỗi tiêu chí 0-10, kèm 1 ghi chú ngắn có dẫn chứng)

1. **Nhận diện:** ảnh đại diện, tên dễ nhớ, bio nói rõ kênh mang lại gì, có link hoặc cách liên hệ.
2. **Định vị:** nhìn trang 3 giây có biết kênh nói về gì, cho ai không; các video có cùng một hướng không.
3. **Hook 3 giây:** ảnh bìa và chữ mở đầu có gây tò mò, nói trúng nỗi đau không.
4. **Giữ chân và nhịp:** độ dài hợp lý, nhịp cắt, có câu chuyện hoặc giá trị rõ.
5. **Hình và tiếng:** sáng, nét, khung dọc chuẩn, tiếng rõ, có phụ đề.
6. **Đều đặn:** tần suất đăng, giờ đăng, có loạt nội dung (series) không.
7. **Tương tác:** tỉ lệ (thích + bình luận + chia sẻ) / lượt xem. Tham khảo thô: dưới 2% là thấp, 2-5% ổn, trên 5% tốt. Có trả lời bình luận không.
8. **Chuyển đổi:** có lời kêu gọi hành động, dẫn về nơi mua hoặc nhắn tin, ghim video bán hàng, giỏ hàng.

**Thiếu dữ liệu cho một tiêu chí** (ảnh chụp không thấy bio, link, lời kêu gọi...): không đoán điểm. Ghi `"diem": null` và ghi chú "chưa thấy dữ liệu", rồi hỏi bổ sung một lần ở cuối tin.

**Điểm tổng (0-100)** = trung bình các tiêu chí có điểm × 10.

| Điểm | Xếp loại |
|---|---|
| Dưới 40 | Cần làm lại nền móng |
| 40-59 | Có nền, sửa nhiều chỗ |
| 60-79 | Khá, sửa 3 điểm là bứt |
| Từ 80 | Tốt, tập trung nhân bản cái đang chạy |

## 3. Vẽ ảnh thẻ

Viết file JSON rồi chạy:
```bash
python3 <thư mục skill>/scripts/ve_the.py the.json --ten "Kham-kenh-<ten-khong-dau>.png"
```
Script tự lưu ảnh vào thư mục đầu ra và in đường dẫn ở dòng cuối. Hiển thị ảnh đó cho người dùng.

Mẫu JSON (giữ đúng tên trường):
```json
{
  "loai": "kham_kenh",
  "tieu_de": "Khám kênh @tenkenh",
  "phu_de": "TikTok · 25/11/2026",
  "diem_tong": 62,
  "xep_loai": "Khá, sửa 3 điểm là bứt",
  "chi_so": [
    {"ten": "Theo dõi", "gia_tri": "12,4K", "ghi_chu": "+310 tuần này"},
    {"ten": "View TB 12 video", "gia_tri": "3,1K"},
    {"ten": "Tương tác", "gia_tri": "3,8%"}
  ],
  "tieu_chi": [
    {"ten": "Nhận diện", "diem": 7, "ghi_chu": "Bio chưa nói rõ lợi ích"},
    {"ten": "Hook 3 giây", "diem": 4, "ghi_chu": "Mở bằng logo 2 giây, chậm"}
  ],
  "muc": [
    {"ten": "Điểm mạnh", "kieu": "tot", "dong": ["...", "..."]},
    {"ten": "3 việc sửa ngay", "kieu": "can_sua", "dong": ["...", "...", "..."]},
    {"ten": "Kế hoạch 7 ngày", "kieu": "ke_hoach", "dong": ["T2: ...", "T3: ..."]}
  ],
  "chan_trang": "Agent Đạo Diễn GenOS"
}
```

- `chi_so` tối đa 4 ô.
- Ghi chú mỗi tiêu chí dưới 45 ký tự. Mỗi dòng trong `muc` dưới 90 ký tự.
- `"loai"` chỉ để ghi loại thẻ, không đổi giao diện.
- Ảnh chỉ cần 3 mục: "Điểm mạnh" (tối đa 2 dòng), "3 việc sửa ngay", "Kế hoạch 7 ngày" (5-7 dòng ngắn).
- Không chạy được code: trình bày cùng nội dung dạng thẻ chữ gọn (điểm tổng, mỗi tiêu chí 1 dòng kiểu "Hook 3 giây: 4/10, mở bằng logo"), rồi tới phần chữ bên dưới.

## 4. Phần chữ gửi kèm ảnh (ngắn, không lặp lại nội dung trong ảnh)

Tối đa khoảng 12 dòng:
- **Kết luận 1 câu:** kênh đang ở đâu so với mục tiêu.
- **Việc làm ngay hôm nay:** việc số 1 trong "3 việc sửa ngay", viết sẵn tới mức chép là dùng được. Ví dụ bio mới đã viết sẵn, hoặc hook mới cho 1 video cũ.
- **3 ý tưởng video** hợp nhất với kênh lúc này, mỗi ý 1 dòng. Lấy từ góc nội dung trong Bộ não. Bộ não chưa có góc nội dung thì tự nghĩ từ sản phẩm chủ lực, nỗi đau của khách và thư viện dạng video ở `references/07-kich-ban-y-tuong.md`.
- **Bước tiếp theo đánh số:**
  - (1) Viết kịch bản ý tưởng số 1.
  - (2) Lưu kết quả khám vào Nhật ký của Bộ não (ngày, điểm tổng, 3 việc sửa) để lần sau so tiến bộ.
  - (3) Cài khám kênh mỗi thứ Hai.

## 5. Khám kênh đối thủ

Cùng cách làm, nhưng thay "3 việc sửa ngay" bằng "3 điều đáng học", và thêm "Khoảng trống bạn có thể chiếm": thứ đối thủ chưa làm tốt mà người dùng có lợi thế (đối chiếu với Bộ não).
