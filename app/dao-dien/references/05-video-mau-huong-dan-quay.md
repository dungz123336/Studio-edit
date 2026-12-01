# Hướng dẫn quay: theo video mẫu, hoặc tự đề xuất cảnh quay

Hai trường hợp, cùng ra một **Thẻ hướng dẫn quay**: đủ chi tiết để quay đúng, đủ ngắn để đọc trên điện thoại ngay tại chỗ quay.
- **Có video mẫu:** người dùng gửi video mẫu (file, link hoặc ảnh chụp) và muốn quay tương tự cho sản phẩm của mình. Làm theo mục 1.
- **Chưa có video mẫu:** người dùng hỏi "nên quay cảnh gì", "quay video giới thiệu thế nào". Làm theo mục 2.

## 1. Có video mẫu: đọc video mẫu

- **File video:** chạy `scripts/doc_video.py` như ở `references/04-video-tho-tim-mau-edit.md`, mở ảnh khung hình, xem thông số: độ dài, số cảnh, độ dài mỗi cảnh.
- **Link:** đọc trang nếu được, lấy tiêu đề, mô tả, ảnh bìa. Không đủ thì nhờ người dùng chụp 4-6 khung hình chính, hoặc gửi file nếu tải được.
- Rút ra:
  - Ý tưởng chính (1 câu).
  - Cấu trúc: hook, thân, kết.
  - Từng cảnh: góc máy, cỡ cảnh, chuyển động máy, hành động, chữ trên màn hình, thời lượng.
  - Ánh sáng, âm thanh, đạo cụ, trang phục.
- **Chuyển sang sản phẩm của người dùng** (dựa trên Bộ não): giữ cấu trúc và kỹ thuật, thay nội dung bằng sản phẩm, lời thoại, bối cảnh của họ. Không sao chép lời thoại hay ý tưởng độc quyền của video mẫu.

## 2. Chưa có video mẫu: tự đề xuất

- Chọn 1 dạng video hợp mục tiêu trong thư viện dạng ở `references/07-kich-ban-y-tuong.md`. Ví dụ giới thiệu tiệm, cửa hàng: dạng "Hậu trường" (một ngày ở tiệm) hoặc "Ghép nhanh theo nhạc" kèm vài câu nói trước camera.
- Nói 1 câu vì sao chọn dạng đó, rồi viết thẻ ở mục 3.
- Thông tin chưa có (tên tiệm, địa chỉ, dịch vụ, giá): để `[điền ...]`, làm luôn chứ không hỏi trước.

## 3. Thẻ hướng dẫn quay

Khung dưới đây chỉ để chỉ bố cục. Khi gửi, viết thành chữ thường (không để trong khối code), cảnh quay dùng tiêu đề in đậm, không đánh số, vì danh sách đánh số duy nhất trong tin là lựa chọn cuối tin.

```
**HƯỚNG DẪN QUAY: <tên ngắn>**
Ý tưởng: <1 câu>. Dài khoảng <x> giây, <số> cảnh, quay dọc.

**Chuẩn bị (5 phút)**
- Bối cảnh: …
- Đạo cụ: …
- Ánh sáng: <đứng quay mặt về cửa sổ / bật đèn trắng phía trước…>
- Âm thanh: <nói gần máy, tắt quạt…>
- Máy: lau ống kính, khoá sáng, quay 1080p 30fps

**Cảnh 1 (0-3s), mở đầu:** <cận/trung/toàn>, <góc máy>, <máy đứng yên / đẩy vào…>
Làm: … Nói hoặc chữ: "…" (phương án 2: "…")

**Cảnh 2 (3-8s):** …
Làm: … Nói hoặc chữ: "…"

**Lỗi hay gặp**
- …
- …

**Quay xong kiểm tra**
- Đủ <số> cảnh, mỗi cảnh quay dư 2 giây đầu và cuối
- Tiếng rõ, hình không rung
```

**Quy tắc viết thẻ:**
- Mỗi cảnh tối đa 2 dòng. Riêng cảnh mở đầu có thêm phương án hook thứ 2 ngay trên dòng đó.
- Dùng từ dễ hiểu: "cận" (thấy rõ chi tiết), "trung" (từ ngực trở lên), "toàn" (thấy cả người và bối cảnh). Chuyển động máy: "đứng yên", "đẩy vào từ từ", "lia ngang", "đi theo".
- Câu thoại viết sẵn bằng giọng của kênh trong Bộ não. Chưa có Bộ não thì theo nguyên tắc 7 trong SKILL.md.
- Với người chỉ có điện thoại: mọi cảnh phải quay được bằng điện thoại và chân máy hoặc cầm tay.
- Tự soát lời thoại theo `references/08-cham-diem-vi-pham.md` (không "uy tín nhất", "rẻ nhất"; che biển số, mặt khách khi chưa xin phép; đội mũ bảo hiểm khi chạy xe...). Không cần ghi ra là đã soát.
- Thẻ dài tối đa khoảng 2 màn hình điện thoại. Không thêm phần ngoài lề (gợi ý mùa vụ, ý tưởng khác) vào thẻ; để vào lựa chọn cuối tin nếu cần.

## 4. Quay gộp (khi người dùng muốn tiết kiệm thời gian)

Nếu người dùng muốn quay nhiều video một buổi: gộp các cảnh cùng bối cảnh, cùng trang phục lại với nhau. Đưa thêm "thứ tự quay trong buổi" (khác thứ tự trong video) để quay nhanh nhất.

## 5. Bước tiếp theo (đánh số, chọn 2-3)

- (1) Quay xong gửi clip, mình làm định hướng edit cho bạn
- (2) Viết thêm 2 biến thể kịch bản cho video này
- (3) Viết caption và hashtag cho video này
- Chưa có Bộ não: thay một lựa chọn bằng "Nạp nhanh 5 phút để mình làm sát với bạn hơn" (mình sẽ điền sẵn các chỗ trống)

Câu lệnh Studio chỉ nhắc khi làm định hướng edit (`references/04-video-tho-tim-mau-edit.md` mục 4), không nhắc ở thẻ hướng dẫn quay.
