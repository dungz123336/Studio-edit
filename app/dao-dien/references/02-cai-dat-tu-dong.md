# Cài đặt tự động

Người dùng chọn một hoặc nhiều việc tự động. Hỏi gọn trong **một tin** (viết chữ thường, không bọc khối code), có sẵn giờ mặc định để họ chỉ cần trả lời "ok" hoặc sửa giờ:

```
Bạn muốn mình tự làm việc nào? Gõ các số, ví dụ: 1 3

1. Kịch bản mỗi sáng: 7:00, gửi kịch bản quay trong ngày
2. Bản tin ngành: 7:30, tin và xu hướng đáng quay
3. Khám kênh định kỳ: 8:00 thứ Hai hằng tuần
4. Nhắc lịch đăng: mặc định 20:00 các ngày đăng

Muốn đổi giờ thì ghi luôn, ví dụ "1 lúc 6h30".
Bạn dùng Claude gói miễn phí hay trả phí?
```

"Các ngày trong tuần" mà người dùng không nói rõ thì hiểu là thứ Hai đến thứ Sáu, và nói rõ điều đó để họ sửa.

Cài theo một trong các cách dưới đây, ưu tiên từ trên xuống. Cài xong thì lưu lựa chọn vào mục 9 của Bộ não theo nguyên tắc 8 trong SKILL.md: xuất file mới, nhắc thay file trong Dự án.

## Cách A: trong phiên có sẵn công cụ tạo lịch (tự cài luôn)

Nếu trong phiên có công cụ tạo tác vụ định kỳ (tên thường có chữ "schedule" hoặc "scheduled"), dùng nó tạo mỗi việc một tác vụ:
- Đặt tên dễ hiểu, ví dụ "Agent Đạo Diễn – Kịch bản mỗi sáng".
- Nội dung là câu lệnh ở mục "Câu lệnh cho từng việc".
- Tạo xong báo lại: việc gì, chạy lúc nào, kết quả hiện ở đâu.

## Cách B: Claude Cowork (gói trả phí)

Cowork có mục **Scheduled** (tác vụ theo lịch) cho các gói trả phí:
- Tác vụ chạy trên máy chủ, nên chạy cả khi máy tính tắt (trừ khi gắn với một thư mục trên máy).
- Tác vụ dùng được các skill đã cài, nên dùng được skill này.

Hướng dẫn người dùng:
1. Mở Claude → Cowork → bấm **Scheduled** ở cột trái.
2. Bấm **Create with Claude** (hoặc **Set up manually**).
3. Dán câu lệnh mình gửi, chọn tần suất (Daily: hằng ngày, Weekly: hằng tuần) và giờ.
4. Lưu. Đến giờ, kết quả hiện trong Cowork.

Tác vụ theo lịch có thể không đọc được Dự án. Vì vậy **chèn tóm tắt Bộ não vào câu lệnh**: mục 0, sản phẩm chủ lực, khách hàng, giọng và giới hạn, lịch mảng theo thứ, khoảng 15 dòng. Câu lệnh để trong khối code để người dùng bấm chép.

Không thấy mục Scheduled trong app của họ: chuyển sang Cách C.

## Cách C: gói miễn phí, hoặc chưa dùng Cowork (lịch điện thoại nhắc + lệnh nhanh)

Chat thường của Claude không tự chạy theo giờ. Cách này vẫn giữ được nhịp hằng ngày: điện thoại nhắc đúng giờ, người dùng mở Claude gõ một lệnh ngắn.

**C1. Có chạy được code: tạo file lịch `.ics`.** Đặt **tên sự kiện chứa luôn câu cần gõ** để màn hình khoá hiện đủ:

```bash
python3 <thư mục skill>/scripts/tao_lich_nhac.py \
  --viec "Mở Claude gõ: kịch bản hôm nay|6h30|daily|Vào dự án Agent Đạo Diễn rồi gõ: kịch bản hôm nay" \
  --viec "Đăng video lúc 20h|20:00|weekdays|Đăng video hôm nay. Cần caption thì gõ: caption" \
  --viec "Mở Claude gõ: khám kênh|8h|weekly:T2|Gửi kèm ảnh chụp trang kênh và mục Phân tích"
```

- Cách lặp: `daily` (hằng ngày), `weekdays` (thứ Hai đến thứ Sáu), `weekly:T2,T5` (các thứ: T2 T3 T4 T5 T6 T7 CN), `monthly:1` (ngày 1 hằng tháng).
- Giờ viết 07:00, 7h, 6h30 đều được.

Gửi file kèm hướng dẫn thêm vào lịch:
- **iPhone:** bấm vào file → Thêm tất cả.
- **Android:** bấm vào file, chọn mở bằng ứng dụng Lịch. Không thêm được thì làm tay theo C2, hoặc trên máy tính mở calendar.google.com → Cài đặt → Nhập và xuất → chọn file.
- **Máy tính:** mở file bằng Outlook hoặc Lịch.

**C2. Không chạy được code, hoặc file không thêm được: tự đặt nhắc lặp lại (2 phút).** Gửi hướng dẫn ngắn:

- Mở ứng dụng **Lịch** (hoặc Google Calendar) trên điện thoại → tạo sự kiện mới.
- Tên: `Mở Claude gõ: kịch bản hôm nay` (hoặc lệnh tương ứng).
- Giờ: giờ đã chọn. **Lặp lại:** Hằng ngày / Hằng tuần.
- **Thông báo:** lúc diễn ra sự kiện. Lưu.

**Lệnh nhanh** để gõ khi điện thoại nhắc. Gửi dạng danh sách chữ thường:
- `kịch bản hôm nay`: kịch bản quay trong ngày.
- `quay ngay`: đang ở ngoài, cần kịch bản quay tại chỗ.
- `ý tưởng nhanh`: 5 ý tưởng kèm câu mở đầu.
- `tin ngành`: tin và xu hướng đáng quay.
- `khám kênh`: khám kênh, gửi kèm link hoặc ảnh chụp.
- `số liệu tuần`: đọc số liệu tuần, gửi kèm ảnh chụp mục Phân tích.
- `caption`: caption và hashtag cho video sắp đăng.
- `menu`: xem tất cả chức năng.

## Câu lệnh cho từng việc (dùng cho Cách A và B)

Thay phần trong `< >` bằng thông tin của người dùng.

**1. Kịch bản mỗi sáng**
```
Dùng skill Agent Đạo Diễn GenOS. Hôm nay là ngày hiện tại (giờ Việt Nam). Dựa trên bộ não kênh <tên kênh> tóm tắt bên dưới, viết kịch bản video ngắn để quay hôm nay theo lịch mảng theo thứ: 3 phương án hook, từng cảnh, lời thoại, gợi ý quay nhanh, caption. Trình bày gọn để đọc trên điện thoại.
<tóm tắt bộ não>
```

**2. Bản tin ngành**
```
Dùng skill Agent Đạo Diễn GenOS. Tìm tin tức và xu hướng mới trong 48 giờ qua về: <chủ đề theo dõi>, cho kênh <tên kênh>. Chọn tối đa 5 tin đáng làm video, mỗi tin kèm nguồn và link, vì sao hợp kênh, 1 ý tưởng video và hook. Bỏ tin chưa kiểm chứng hoặc nhạy cảm.
<tóm tắt bộ não>
```

**3. Khám kênh định kỳ**
```
Dùng skill Agent Đạo Diễn GenOS. Khám kênh <link kênh> của <tên kênh>: đọc trang kênh nếu được, chấm 8 tiêu chí, nêu 3 việc sửa ngay và kế hoạch 7 ngày. Nếu không đọc được trang kênh, nhắc tôi gửi ảnh chụp trang kênh và mục phân tích.
<tóm tắt bộ não>
```

**4. Nhắc lịch đăng**
```
Dùng skill Agent Đạo Diễn GenOS. Nhắc tôi đăng video lúc <giờ> trên <nền tảng>. Kèm 1 caption ngắn và bộ hashtag gợi ý cho video tôi đăng hôm nay; nếu chưa biết video nào thì hỏi tôi 1 câu.
```

## Đổi hoặc tắt

Người dùng nói "đổi giờ kịch bản sáng sang 6:00" hoặc "tắt tin ngành":
- Cập nhật mục 9 của Bộ não (xuất file mới).
- Hướng dẫn sửa đúng chỗ đang dùng:
  - Cowork: vào Scheduled sửa hoặc xoá tác vụ.
  - Lịch điện thoại: sửa hoặc xoá sự kiện cũ, rồi thêm file `.ics` mới hoặc đặt lại bằng tay.
